using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace WRMY.Opening
{
	public class OpeningCuts : MonoBehaviour
	{
		private class Heart
		{
			public RectTransform rect;

			public Vector2 home;

			public Vector2 dir;

			public float amp;

			public float period;

			public float phase;
		}

		[CompilerGenerated]
		private sealed class _003CArinIn_003Ed__42 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public OpeningCuts _003C_003E4__this;

			private List<Heart>.Enumerator _003C_003E7__wrap1;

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
			public _003CArinIn_003Ed__42(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			unsafe void IDisposable.Dispose()
			{
				//IL_005a: Unknown result type (might be due to invalid IL or missing references)
				//IL_005f: Expected VT, but got Unknown
				//IL_0068: Expected Ref, but got VT
				if (_003C_003E1__state == -3 || _003C_003E1__state == 2)
				{
					_ = 4294967295L;
					object obj = default;
					List<Heart>.Enumerator enumerator = (List<Heart>.Enumerator)(obj + 40);
					((List<Heart>.Enumerator*)enumerator)->Dispose();
				}
			}

			private unsafe bool MoveNext()
			{
				//IL_01c6: Expected Obj, but got I
				//IL_01cf: Expected Obj, but got I
				//IL_001b: Expected Obj, but got I
				//IL_007d: Expected Obj, but got I
				//IL_0341: Expected VT, but got I
				//IL_034a: Expected Ref, but got VT
				//IL_03ec: Expected Obj, but got I
				//IL_03f5: Expected Obj, but got I
				//IL_0216: Expected Obj, but got Ref
				//IL_021f: Expected Obj, but got Ref
				//IL_038a: Expected VT, but got I
				//IL_0393: Expected Ref, but got VT
				//IL_00d0: Expected Obj, but got I
				//IL_0104: Expected Obj, but got I
				//IL_0265: Expected Obj, but got I
				//IL_0136: Expected Obj, but got I
				//IL_016a: Expected Obj, but got I
				//IL_0173: Expected Obj, but got I
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v43 @ stack_8_v2 (Il2CppMethodInfo)+10]");
				bool flag = (nint)0 == 0;
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v43 @ stack_8_v2 (Il2CppMethodInfo)+10]");
					Component component = (Component)(-1);
					if (!flag)
					{
						if ((nint)component != 1)
						{
							return false;
						}
						_ = 4294967293L;
					}
					else
					{
						_ = 4294967295L;
						if (((OpeningCuts)num)._hearts == null)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						_ = 4294967293L;
					}
					nint num2 = default;
					List<object>.Enumerator enumerator = (List<object>.Enumerator)(num2 + 40);
					if (((List<object>.Enumerator*)enumerator)->MoveNext())
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v43 @ stack_8_v2 (Il2CppMethodInfo)+38]");
						component = (Component)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v43 @ stack_8_v2 (Il2CppMethodInfo)+38]");
						if ((nint)0 != 0)
						{
							component = (Component)(nint)((UnityEngine.Object)component).m_CachedPtr;
							if (((UnityEngine.Object)component).m_CachedPtr != (IntPtr)0)
							{
								Image component2 = ((Component)(nint)((UnityEngine.Object)component).m_CachedPtr).GetComponent<Image>();
								IEnumerator routine = FadeImage(component2, 1f, 0.3f);
								((OpeningCuts)0).Tween(component2, routine);
								WaitForSeconds waitForSeconds = new WaitForSeconds(((OpeningCuts)num).heartStagger);
								_ = 2;
								return true;
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					_ = 4294967295L;
					List<Heart>.Enumerator enumerator2 = (List<Heart>.Enumerator)(num2 + 40);
					((List<Heart>.Enumerator*)enumerator2)->Dispose();
					_ = 0;
					_ = 0;
					return false;
				}
				_ = 4294967295L;
				Image image = null;
				((OpeningCuts)0).Pop("Arin");
				bool flag2 = ((OpeningCuts)num)._hearts == null;
				image = null;
				if (!flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					List<object>.Enumerator enumerator3 = default;
					float num3 = default;
					while (true)
					{
						if (enumerator3.MoveNext())
						{
							bool flag3 = num3 == 0f;
							image = (Image)(&enumerator3);
							Component component = (Component)(&enumerator3);
							if (!flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v482 @ stack_-58 (System.Single)+10]");
								if ((nint)0 == 0)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v482 @ stack_-58 (System.Single)+10]");
								Image component3 = ((Component)0).GetComponent<Image>();
								SetAlpha(component3, 0f);
								continue;
							}
							throw new NullReferenceException();
						}
						((List<Heart>.Enumerator*)(&enumerator3))->Dispose();
						((OpeningCuts)num)._heartsOn = true;
						WaitForSeconds waitForSeconds2 = new WaitForSeconds(((OpeningCuts)num).popTime);
						_ = 1;
						return true;
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			private unsafe void _003C_003Em__Finally1()
			{
				//IL_0014: Expected I4, but got I8
				//IL_001a: Unknown result type (might be due to invalid IL or missing references)
				//IL_001f: Expected VT, but got Unknown
				//IL_0028: Expected Ref, but got VT
				_003C_003E1__state = -1;
				List<Heart>.Enumerator enumerator = (List<Heart>.Enumerator)(this + 40);
				((List<Heart>.Enumerator*)enumerator)->Dispose();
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
		private sealed class _003CCanHit_003Ed__39 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public OpeningCuts _003C_003E4__this;

			private Image _003Cpanel_003E5__2;

			private Image _003Ccan_003E5__3;

			private Image _003Ctrail_003E5__4;

			private RectTransform _003Ccrt_003E5__5;

			private Vector2 _003Cstart_003E5__6;

			private Vector2 _003Cimpact_003E5__7;

			private Vector2 _003Cend_003E5__8;

			private float _003Ct_003E5__9;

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
			public _003CCanHit_003Ed__39(int _003C_003E1__state)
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
				//IL_0640: Expected I4, but got I8
				//IL_0907: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_00d4: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_0687: Unknown result type (might be due to invalid IL or missing references)
				//IL_068c: Expected Ref, but got Unknown
				//IL_00a1: Expected I4, but got I8
				//IL_006e: Expected I4, but got I8
				//IL_06e8: Unknown result type (might be due to invalid IL or missing references)
				//IL_06ed: Expected Ref, but got Unknown
				//IL_0730: Unknown result type (might be due to invalid IL or missing references)
				//IL_0735: Expected Ref, but got Unknown
				//IL_01a2: Unknown result type (might be due to invalid IL or missing references)
				//IL_01a7: Expected Obj, but got Unknown
				//IL_01d8: Unknown result type (might be due to invalid IL or missing references)
				//IL_01dd: Expected Obj, but got Unknown
				//IL_02b2: Expected F4, but got I4
				//IL_055a: Expected F4, but got I4
				//IL_061e: Expected VT, but got Ref
				//IL_033f: Expected VT, but got Ref
				//IL_03a4: Expected F4, but got I4
				//IL_05c0: Expected VT, but got Ref
				OpeningCuts openingCuts = _003C_003E4__this;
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
								goto IL_0623;
							}
							_003C_003E1__state = -1;
							if ((object)_003C_003E4__this != null)
							{
								goto IL_0930;
							}
						}
						else
						{
							_003C_003E1__state = -1;
							if ((object)_003C_003E4__this != null)
							{
								goto IL_0956;
							}
						}
					}
					else
					{
						_003C_003E1__state = -1;
						if (!(_003Ccan_003E5__3 != null))
						{
							goto IL_0623;
						}
						if ((object)_003Ccan_003E5__3 != null)
						{
							RectTransform rectTransform = _003Ccan_003E5__3.rectTransform;
							_003Ccrt_003E5__5 = rectTransform;
							if ((object)_003C_003E4__this != null)
							{
								Vector2 vector = _003C_003E4__this.Layout("Cut01_Can");
								Vector2 vector2 = _003C_003E4__this.Layout("Cut01_Panel");
								Vector2 vector3 = openingCuts.canStart - vector2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (WRMY.Opening.OpeningCuts)+8C]");
								object obj4 = default;
								object obj3 = 0 - obj4;
								_003Cstart_003E5__6 = vector3;
								Vector2 vector4 = openingCuts.canImpact - vector2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (WRMY.Opening.OpeningCuts)+94]");
								object obj5 = 0 - obj4;
								_003Cimpact_003E5__7 = vector4;
								object obj7 = default;
								object obj6 = obj7 - obj4;
								Vector2 vector5 = vector - vector2;
								_003Cend_003E5__8 = vector5;
								_003Ct_003E5__9 = 0f;
								goto IL_0956;
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null && openingCuts._img != null)
					{
						if (!((Dictionary<object, object>)(object)openingCuts._img).TryGetValue((object)"Cut01_Panel", out *(object*)(this + 40)))
						{
							goto IL_0623;
						}
						if (openingCuts._img != null)
						{
							bool flag2 = ((Dictionary<object, object>)(object)openingCuts._img).TryGetValue((object)"Cut01_Can", out *(object*)(this + 48));
							if (openingCuts._img != null)
							{
								bool flag3 = ((Dictionary<object, object>)(object)openingCuts._img).TryGetValue((object)"Cut01_Trail", out *(object*)(this + 56));
								if (!(_003Ccan_003E5__3 != null))
								{
									goto IL_0806;
								}
								if ((object)_003Ccan_003E5__3 != null)
								{
									GameObject gameObject = _003Ccan_003E5__3.gameObject;
									if ((object)gameObject != null)
									{
										gameObject.SetActive(value: true);
										SetGroupAlpha(_003Ccan_003E5__3, 1f);
										SetAlpha(_003Ccan_003E5__3, 0f);
										goto IL_0806;
									}
								}
							}
						}
					}
				}
				goto IL_08f9;
				IL_0930:
				Vector2 vector7 = default;
				object obj8 = default;
				if (openingCuts.canBounce > _003Ct_003E5__9)
				{
					float deltaTime = Time.deltaTime;
					float num = (_003Ct_003E5__9 = deltaTime + _003Ct_003E5__9) / openingCuts.canBounce;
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
					float num2 = 1f - num;
					float num3 = num2 * num2;
					float num4 = 1f - num3;
					Vector2 vector6 = Vector2.Lerp(vector7, vector7, num4);
					if ((object)_003Ccrt_003E5__5 != null)
					{
						_003Ccrt_003E5__5.anchoredPosition = vector7;
						if (0f > num4 || num4 > 1f)
						{
						}
						if ((object)_003Ccrt_003E5__5 != null)
						{
							_003Ccrt_003E5__5.localEulerAngles = (Vector3)(&obj8);
							_003C_003E2__current = null;
							_003C_003E1__state = 3;
							goto IL_0a9f;
						}
					}
				}
				else if ((object)_003Ccrt_003E5__5 != null)
				{
					_003Ccrt_003E5__5.anchoredPosition = vector7;
					if ((object)_003Ccrt_003E5__5 != null)
					{
						_003Ccrt_003E5__5.localEulerAngles = (Vector3)(&obj8);
						goto IL_0623;
					}
				}
				goto IL_08f9;
				IL_0a9f:
				return true;
				IL_08f9:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0956:
				if (openingCuts.canFall > _003Ct_003E5__9)
				{
					float deltaTime2 = Time.deltaTime;
					float num5 = (_003Ct_003E5__9 = deltaTime2 + _003Ct_003E5__9) / openingCuts.canFall;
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
					float num6 = num5 * num5;
					if (0f > num6 || num6 > 1f)
					{
					}
					if ((object)_003Ccrt_003E5__5 != null)
					{
						_003Ccrt_003E5__5.anchoredPosition = vector7;
						if (0f > num5 || !(num5 > 1f))
						{
						}
						if ((object)_003Ccrt_003E5__5 != null)
						{
							_003Ccrt_003E5__5.localEulerAngles = (Vector3)(&obj8);
							float num7 = num5 * 4f;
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
							SetAlpha(_003Ccan_003E5__3, num7);
							_003C_003E2__current = null;
							_003C_003E1__state = 2;
							goto IL_0a9f;
						}
					}
				}
				else if ((object)_003Cpanel_003E5__2 != null)
				{
					RectTransform rectTransform2 = _003Cpanel_003E5__2.rectTransform;
					Vector2 home = _003C_003E4__this.Layout("Cut01_Panel");
					_003CShake_003Ed__40 routine = new _003CShake_003Ed__40(0)
					{
						_003C_003E1__state = 0,
						_003C_003E4__this = _003C_003E4__this,
						rt = rectTransform2,
						home = home
					};
					Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
					if (_003Ctrail_003E5__4 != null)
					{
						IEnumerator routine2 = FadeImage(_003Ctrail_003E5__4, 1f, 0.2f);
						_003C_003E4__this.Tween(_003Ctrail_003E5__4, routine2);
					}
					_003Ct_003E5__9 = 0f;
					goto IL_0930;
				}
				goto IL_08f9;
				IL_0623:
				return false;
				IL_0806:
				if (!(_003Ctrail_003E5__4 != null))
				{
					goto IL_08b2;
				}
				if ((object)_003Ctrail_003E5__4 != null)
				{
					GameObject gameObject2 = _003Ctrail_003E5__4.gameObject;
					if ((object)gameObject2 != null)
					{
						gameObject2.SetActive(value: true);
						SetGroupAlpha(_003Ctrail_003E5__4, 1f);
						SetAlpha(_003Ctrail_003E5__4, 0f);
						goto IL_08b2;
					}
				}
				goto IL_08f9;
				IL_08b2:
				_003C_003E4__this.Pop("Cut01_Panel");
				WaitForSeconds waitForSeconds = new WaitForSeconds(openingCuts.canDelay);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				goto IL_0a9f;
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
		private sealed class _003CFadeBgm_003Ed__50 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SoundManager sound;

			public float to;

			public float time;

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
			public _003CFadeBgm_003Ed__50(int _003C_003E1__state)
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
				//IL_00aa: Expected I4, but got I8
				//IL_0227: Expected I4, but got Obj
				//IL_0143: Expected F4, but got I4
				//IL_017f: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					SoundManager soundManager = sound;
					_003C_003E1__state = -1;
					if ((object)sound == null)
					{
						goto IL_0219;
					}
					_003Cfrom_003E5__2 = soundManager.bgmFade;
					_003Ct_003E5__3 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_024a;
					}
					_003C_003E1__state = -1;
				}
				if (time > _003Ct_003E5__3)
				{
					float deltaTime = Time.deltaTime;
					SoundManager soundManager2 = sound;
					float num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3) / time;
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
					if ((object)sound != null)
					{
						float num2 = to - _003Cfrom_003E5__2;
						float num3 = num2 * num;
						float bgmFade = num3 + _003Cfrom_003E5__2;
						soundManager2.bgmFade = bgmFade;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else
				{
					SoundManager soundManager3 = sound;
					if ((object)sound != null)
					{
						soundManager3.bgmFade = to;
						goto IL_024a;
					}
				}
				goto IL_0219;
				IL_024a:
				return false;
				IL_0219:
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
		private sealed class _003CFadeGroup_003Ed__48 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Image img;

			public float to;

			public float time;

			public bool deactivate;

			private CanvasGroup _003Cgroup_003E5__2;

			private float _003Cfrom_003E5__3;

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
			public _003CFadeGroup_003Ed__48(int _003C_003E1__state)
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
				//IL_00b0: Expected I4, but got I8
				//IL_02c0: Expected I4, but got Obj
				//IL_013f: Expected F4, but got I4
				//IL_017b: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					CanvasGroup canvasGroup = Group(img);
					_003Cgroup_003E5__2 = canvasGroup;
					if ((object)_003Cgroup_003E5__2 == null)
					{
						goto IL_02b2;
					}
					float alpha = _003Cgroup_003E5__2.alpha;
					_003Cfrom_003E5__3 = alpha;
					_003Ct_003E5__4 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_02ac;
					}
					_003C_003E1__state = -1;
				}
				if (time > _003Ct_003E5__4)
				{
					float deltaTime = Time.deltaTime;
					float num = (_003Ct_003E5__4 = deltaTime + _003Ct_003E5__4) / time;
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
					if ((object)_003Cgroup_003E5__2 != null)
					{
						float num2 = to - _003Cfrom_003E5__3;
						float num3 = num2 * num;
						float alpha2 = num3 + _003Cfrom_003E5__3;
						_003Cgroup_003E5__2.alpha = alpha2;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)_003Cgroup_003E5__2 != null)
				{
					_003Cgroup_003E5__2.alpha = to;
					if (!deactivate || 0f < to)
					{
						goto IL_02ac;
					}
					if ((object)img != null)
					{
						GameObject gameObject = img.gameObject;
						if ((object)gameObject != null)
						{
							gameObject.SetActive(value: false);
							goto IL_02ac;
						}
					}
				}
				goto IL_02b2;
				IL_02ac:
				return false;
				IL_02b2:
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
		private sealed class _003CFadeImage_003Ed__49 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Image img;

			public float to;

			public float time;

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
			public _003CFadeImage_003Ed__49(int _003C_003E1__state)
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
				//IL_0092: Expected I4, but got I8
				//IL_01be: Expected I4, but got Obj
				//IL_0121: Expected F4, but got I4
				//IL_015d: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)img == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					_003Cfrom_003E5__2 = img.color.a;
					_003Ct_003E5__3 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
				}
				if (time > _003Ct_003E5__3)
				{
					float deltaTime = Time.deltaTime;
					float num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3) / time;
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
					SetAlpha(img, a);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				SetAlpha(img, to);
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
		private sealed class _003COffInOrder_003Ed__41 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public string[] names;

			public OpeningCuts _003C_003E4__this;

			private string[] _003C_003E7__wrap1;

			private int _003C_003E7__wrap2;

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
			public _003COffInOrder_003Ed__41(int _003C_003E1__state)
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
				//IL_0020: Expected I4, but got I8
				//IL_0061: Expected I4, but got I8
				//IL_01e6: Expected I4, but got Obj
				OpeningCuts openingCuts = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E7__wrap1 = names;
					_003C_003E1__state = -1;
					_003C_003E7__wrap2 = 0;
					goto IL_01c9;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0197;
				}
				_003C_003E1__state = -1;
				goto IL_01e6;
				IL_01e6:
				int num = _003C_003E7__wrap2 + 1;
				_003C_003E7__wrap2 = num;
				goto IL_01c9;
				IL_0197:
				return false;
				IL_01c9:
				string[] array = _003C_003E7__wrap1;
				if (_003C_003E7__wrap2 < array.Length)
				{
					string[] array2 = _003C_003E7__wrap1;
					int num2 = _003C_003E7__wrap2;
					if (_003C_003E7__wrap2 < array2.Length)
					{
						if (((Dictionary<object, object>)(object)openingCuts._img).TryGetValue((object)array2[num2], out object value))
						{
							GameObject gameObject = ((Component)value).gameObject;
							if (gameObject.activeSelf)
							{
								openingCuts.FadeOut(array2[num2], openingCuts.offTime);
								WaitForSeconds waitForSeconds = new WaitForSeconds(openingCuts.offInterval);
								_003C_003E2__current = waitForSeconds;
								_003C_003E1__state = 1;
								return true;
							}
						}
						goto IL_01e6;
					}
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
				_003C_003E7__wrap1 = null;
				goto IL_0197;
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
		private sealed class _003CPopIn_003Ed__47 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Image img;

			public OpeningCuts _003C_003E4__this;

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
			public _003CPopIn_003Ed__47(int _003C_003E1__state)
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
				//IL_0092: Expected I4, but got I8
				//IL_01f6: Expected I4, but got Obj
				//IL_014a: Expected F4, but got I4
				//IL_01dd: Expected VT, but got Ref
				//IL_0197: Expected VT, but got Ref
				OpeningCuts openingCuts = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)img == null)
					{
						goto IL_01e8;
					}
					RectTransform rectTransform = img.rectTransform;
					_003Crt_003E5__2 = rectTransform;
					_003Ct_003E5__3 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01e2;
					}
					_003C_003E1__state = -1;
				}
				if ((object)_003C_003E4__this != null)
				{
					Vector3 vector = default;
					if (openingCuts.popTime > _003Ct_003E5__3)
					{
						float deltaTime = Time.deltaTime;
						float num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3) / openingCuts.popTime;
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
						float num2 = 1f - num;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2060");
						float num3 = 1f - num2;
						SetGroupAlpha(img, num3);
						if (0f > num3 || num3 > 1f)
						{
						}
						if ((object)_003Crt_003E5__2 != null)
						{
							_003Crt_003E5__2.localScale = (Vector3)(&vector);
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
					else
					{
						SetGroupAlpha(img, 1f);
						if ((object)_003Crt_003E5__2 != null)
						{
							_003Crt_003E5__2.localScale = (Vector3)(&vector);
							goto IL_01e2;
						}
					}
				}
				goto IL_01e8;
				IL_01e8:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01e2:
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
		private sealed class _003CShake_003Ed__40 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public OpeningCuts _003C_003E4__this;

			public RectTransform rt;

			public Vector2 home;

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
			public _003CShake_003Ed__40(int _003C_003E1__state)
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
				//IL_0038: Expected F4, but got I4
				//IL_006e: Expected I4, but got I8
				//IL_01a2: Expected I4, but got Obj
				OpeningCuts openingCuts = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003Ct_003E5__2 = _003C_003E1__state;
				}
				else if (_003C_003E1__state != 1)
				{
					return false;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					Vector2 anchoredPosition = default;
					if (openingCuts.shakeTime > _003Ct_003E5__2)
					{
						float deltaTime = Time.deltaTime;
						float num = (_003Ct_003E5__2 = deltaTime + _003Ct_003E5__2);
						float num2 = num / openingCuts.shakeTime;
						if (0f > num2 || num2 > 1f)
						{
						}
						float num3 = num * 90f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						float num4 = num * 70f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2F30");
						if ((object)rt != null)
						{
							rt.anchoredPosition = anchoredPosition;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
					else if ((object)rt != null)
					{
						rt.anchoredPosition = anchoredPosition;
						return false;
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

		private const string ArtDir = "OpeningCuts/";

		[Header("Line numbers (Arin_opening_opening.csv, 0-based)")]
		public int canLine = 5;

		public int classmatesLine = 9;

		public int schoolOffLine = 16;

		public int roomLine = 17;

		public int ytubeOffLine = 21;

		public int arinLine = 23;

		[Tooltip("Lines that darken the screen and lower the BGM, with the matching values below")]
		public int[] darkenLines = new int[4] { 30, 31, 32, 33 };

		public float[] darkenAlpha = new float[4] { 0.3f, 0.5f, 0.7f, 1f };

		public float[] bgmVolume = new float[4] { 0.7f, 0.5f, 0.3f, 0f };

		[Header("Timings")]
		public float popTime = 0.25f;

		public float popScale = 1.04f;

		public float offTime = 0.25f;

		public float offInterval = 0.3f;

		public float darkenTime = 1f;

		public Color background;

		[Header("Can")]
		public float canDelay = 0.15f;

		public float canFall = 0.28f;

		public float canBounce = 0.4f;

		public float shakeTime;

		public float shakeAmount;

		public Vector2 canStart;

		public Vector2 canImpact;

		public float canArcHeight;

		[Header("Hearts")]
		public float heartStagger;

		public Vector2 heartAmplitude;

		public Vector2 heartPeriod;

		public float heartTilt;

		public float heartPulse;

		private readonly Dictionary<string, Image> _img;

		private readonly Dictionary<UnityEngine.Object, Coroutine> _tweens;

		private readonly List<Heart> _hearts;

		private RectTransform _root;

		private Image _black;

		private SoundManager _sound;

		private bool _heartsOn;

		private readonly Dictionary<string, Rect> _layout;

		private static readonly (string name, float x, float y, float w, float h)[] CutLayout;

		public unsafe void Build(Transform canvas, SoundManager sound)
		{
			//IL_0056: Expected I, but got Obj
			//IL_00b0: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b5: Expected I, but got Unknown
			//IL_01f4: Expected I, but got Obj
			//IL_0129: Expected I, but got Obj
			//IL_02b7: Expected I, but got Obj
			//IL_014e: Expected I, but got Obj
			//IL_0270: Expected I, but got Obj
			//IL_0180: Expected I, but got Obj
			//IL_02a1: Expected I, but got Obj
			//IL_02fd: Expected I, but got Obj
			//IL_01a4: Expected I, but got Obj
			//IL_0335: Expected VT, but got Ref
			//IL_0365: Expected I, but got Obj
			//IL_03c8: Expected I, but got Obj
			//IL_0c4f: Expected I, but got Obj
			//IL_0420: Expected Obj, but got F4
			//IL_05c7: Expected I, but got Obj
			//IL_0464: Expected Obj, but got F4
			//IL_0aad: Expected I, but got Obj
			//IL_0c15: Expected VT, but got Ref
			//IL_0c15: Expected Obj, but got F4
			//IL_0ae3: Expected I, but got Obj
			//IL_061f: Expected I, but got Obj
			//IL_0b0a: Expected Obj, but got I
			//IL_0670: Expected I, but got Obj
			//IL_06e6: Expected Obj, but got F4
			//IL_0729: Expected VT, but got Ref
			//IL_0729: Expected Obj, but got F4
			//IL_085c: Expected VT, but got F4
			//IL_08e2: Expected Obj, but got I4
			//IL_0988: Expected F4, but got I4
			//IL_0c9a: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c9f: Expected Obj, but got Unknown
			//IL_0d63: Expected Obj, but got I4
			//IL_0954: Expected Obj, but got I4
			//IL_0a13: Expected F4, but got I4
			//IL_0d95: Unknown result type (might be due to invalid IL or missing references)
			//IL_0d9a: Expected Obj, but got Unknown
			//IL_0e46: Expected I, but got Obj
			//IL_09df: Expected Obj, but got I4
			//IL_0a51: Expected F4, but got I4
			_sound = sound;
			Transform transform = Letterbox16x9.ContentRoot(canvas);
			string[] array = new string[3];
			bool flag = array == null;
			nint num = (nint)typeof(string[]);
			if (!flag)
			{
				array[0] = "cut_1";
				array[1] = "cut_2";
				array[2] = "cut_3";
				num = (nint)(array + 48);
				int num2 = 0;
				int num3 = 0;
				Color color = default;
				float num5 = default;
				List<KeyValuePair<string, Rect>>.Enumerator enumerator = default;
				float num6 = default;
				Vector2 parentCenter = default;
				Vector2 vector2 = default;
				List<KeyValuePair<string, Rect>>.Enumerator enumerator2 = default;
				object obj = default;
				while (true)
				{
					if (num3 < array.Length)
					{
						if ((object)transform == null)
						{
							break;
						}
						Transform transform2 = transform.Find(array[num2]);
						bool flag2 = transform2 != null;
						bool flag3 = !flag2;
						num = (nint)transform2;
						if (!flag3)
						{
							bool flag4 = (object)transform2 == null;
							num = (nint)transform2;
							if (flag4)
							{
								break;
							}
							GameObject gameObject = transform2.gameObject;
							bool flag5 = (object)gameObject == null;
							num = (nint)transform2;
							if (flag5)
							{
								break;
							}
							gameObject.SetActive(value: false);
							num = (nint)gameObject;
						}
						num2++;
						num3 = num2;
						continue;
					}
					RectTransform root = NewRect("OpeningCuts", transform);
					_root = root;
					num = (nint)_root;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804BEF00");
					if ((object)transform == null)
					{
						break;
					}
					Transform transform3 = transform.Find("Gray");
					int siblingIndex2;
					if (transform3 != null)
					{
						bool flag6 = (object)transform3 == null;
						num = (nint)transform3;
						if (flag6)
						{
							break;
						}
						int siblingIndex = transform3.GetSiblingIndex();
						siblingIndex2 = siblingIndex + 1;
						num = (nint)transform3;
					}
					else
					{
						siblingIndex2 = 0;
						num = (nint)transform3;
					}
					if ((object)_root == null)
					{
						break;
					}
					_root.SetSiblingIndex(siblingIndex2);
					Image image = NewImage("Background", _root, null);
					bool flag7 = (object)image == null;
					num = unchecked((nint)"Background");
					if (flag7)
					{
						break;
					}
					RectTransform rectTransform = image.rectTransform;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804BEF00");
					image.color = (Color)(&color);
					List<KeyValuePair<string, Rect>> list = LoadLayout();
					Dictionary<string, string> dictionary = new Dictionary<string, string>();
					bool flag8 = dictionary == null;
					num = (nint)dictionary;
					if (flag8)
					{
						break;
					}
					((Dictionary<object, object>)(object)dictionary).Add((object)"Cut01_Trail", (object)"Cut01_Panel");
					((Dictionary<object, object>)(object)dictionary).Add((object)"Cut01_Can", (object)"Cut01_Panel");
					((Dictionary<object, object>)(object)dictionary).Add((object)"Room_Ytube", (object)"Room");
					bool flag9 = list == null;
					num = (nint)dictionary;
					if (flag9)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18100C530");
					object value = null;
					float num4 = num5;
					while (enumerator.MoveNext())
					{
						if (num5 != 0f)
						{
							bool flag10 = ((string)num5).StartsWith("Heart_");
							num4 = num6;
							if (flag10)
							{
								continue;
							}
							RectTransform parent = _root;
							Vector2 mouseClickPosition = ((MousePositionDebug)null).GetMouseClickPosition(num5);
							if (((Dictionary<object, object>)(object)dictionary).TryGetValue((object)num5, out object value2))
							{
								if (_img == null)
								{
									throw new NullReferenceException();
								}
								if (((Dictionary<object, object>)(object)_img).TryGetValue(value2, out value))
								{
									if (value == null)
									{
										throw new NullReferenceException();
									}
									RectTransform rectTransform2 = ((Graphic)value).rectTransform;
									Vector2 vector = Layout((string)value2);
									parent = rectTransform2;
								}
							}
							Image image2 = Place((string)num5, parent, (Rect)(&color), parentCenter);
							bool flag11 = image2 != null;
							bool flag12 = !flag11;
							num4 = num6;
							if (!flag12)
							{
								Hide(image2);
								num4 = num6;
							}
							continue;
						}
						throw new NullReferenceException();
					}
					enumerator.Dispose();
					bool flag13 = _img == null;
					num = (nint)_img;
					if (flag13)
					{
						break;
					}
					bool flag14 = ((Dictionary<object, object>)(object)_img).TryGetValue((object)"Arin", out object value3);
					bool flag15 = !flag14;
					float num7 = num5;
					if (!flag15)
					{
						bool flag16 = value3 == null;
						num = (nint)value3;
						if (flag16)
						{
							break;
						}
						RectTransform rectTransform3 = ((Graphic)value3).rectTransform;
						RectTransform rectTransform4 = NewRect("HeartMask", rectTransform3);
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804BEF00");
						bool flag17 = (object)rectTransform4 == null;
						num = (nint)rectTransform4;
						if (flag17)
						{
							break;
						}
						rectTransform4.offsetMin = vector2;
						rectTransform4.offsetMax = vector2;
						GameObject gameObject2 = rectTransform4.gameObject;
						bool flag18 = (object)gameObject2 == null;
						num = (nint)rectTransform4;
						if (flag18)
						{
							break;
						}
						RectMask2D rectMask2D = gameObject2.AddComponent<RectMask2D>();
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18100C530");
						num7 = num4;
						int num8 = 0;
						RectTransform parent2 = rectTransform4;
						while (enumerator2.MoveNext())
						{
							if (num4 != 0f)
							{
								if (!((string)num4).StartsWith("Heart_"))
								{
									continue;
								}
								Vector2 vector3 = Layout("Arin");
								Image image3 = Place((string)num4, parent2, (Rect)(&obj), parentCenter);
								if (!(image3 != null))
								{
									continue;
								}
								float num9 = (float)num8 * 137.5f;
								float num10 = num9 + 23f;
								float num11 = num10 * ((float)Math.PI / 180f);
								Heart heart = new Heart();
								if ((object)image3 != null)
								{
									RectTransform rectTransform5 = image3.rectTransform;
									if (heart != null)
									{
										heart.rect = rectTransform5;
										RectTransform rectTransform6 = image3.rectTransform;
										if ((object)rectTransform6 != null)
										{
											Vector2 anchoredPosition = rectTransform6.anchoredPosition;
											heart.home = anchoredPosition;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2F30");
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
											heart.dir = (Vector2)num11;
											float num12 = (float)num8 * 0.618f;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
											float num13 = num12 - num12;
											bool flag19 = 0f < num13;
											float num14 = 0f - num13;
											bool flag20 = num14 == 0f;
											bool flag21 = !flag19;
											bool flag22 = !flag20;
											object obj2 = flag22 & flag21;
											if (obj2 == null)
											{
												bool flag23 = num13 < 1f;
												float num15 = num13 - 1f;
												bool flag24 = num15 == 0f;
												bool flag25 = !flag23;
												bool flag26 = !flag24;
												object obj3 = flag26 & flag25;
												if (obj3 != null)
												{
													num13 = 1f;
												}
											}
											else
											{
												num13 = 0f;
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (WRMY.Opening.OpeningCuts)+A4]");
											object obj4 = 0 - heartAmplitude;
											float num16 = (float)obj4 * num13;
											float amp = num16 + (float)heartAmplitude;
											heart.amp = amp;
											Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm6,r15d\"");
											float num17 = 0f * 0.381f;
											float num18 = num17 + 0.2f;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
											float num19 = num18 - num18;
											bool flag27 = 0f < num19;
											float num20 = 0f - num19;
											bool flag28 = num20 == 0f;
											bool flag29 = !flag27;
											bool flag30 = !flag28;
											object obj5 = flag30 & flag29;
											if (obj5 == null)
											{
												bool flag31 = num19 < 1f;
												float num21 = num19 - 1f;
												bool flag32 = num21 == 0f;
												bool flag33 = !flag31;
												bool flag34 = !flag32;
												object obj6 = flag34 & flag33;
												if (obj6 != null)
												{
													num19 = 1f;
												}
											}
											else
											{
												num19 = 0f;
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (WRMY.Opening.OpeningCuts)+AC]");
											object obj7 = 0 - heartPeriod;
											float num22 = (float)obj7 * num19;
											float period = num22 + (float)heartPeriod;
											heart.period = period;
											Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm6,r15d\"");
											float num23 = 0f * 0.27f;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
											float num24 = num23 - num23;
											float num25 = num24 * (float)Math.PI;
											float phase = num25 + num25;
											heart.phase = phase;
											bool flag35 = _hearts == null;
											nint num26 = (nint)typeof(OpeningCuts);
											if (!flag35)
											{
												_hearts.Add(heart);
												SetAlpha(image3, 0f);
												num8++;
												num7 = 0f;
												parent2 = rectTransform4;
												continue;
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						enumerator2.Dispose();
					}
					Image black = NewImage("Black", _root, null);
					_black = black;
					bool flag36 = (object)_black == null;
					num = (nint)_black;
					if (flag36)
					{
						break;
					}
					RectTransform rectTransform7 = _black.rectTransform;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804BEF00");
					num = (nint)_black;
					if ((object)_black == null)
					{
						break;
					}
					object obj8 = num;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1709 @ r8_v27+2A8] (should have been resolved before IL gen)");
					return;
				}
			}
			throw new NullReferenceException();
		}

		public void OnLine(int line)
		{
			UnityEngine.Object root = _root;
			if (!(_root != null))
			{
				return;
			}
			if (line == canLine)
			{
				_003CCanHit_003Ed__39 obj = new _003CCanHit_003Ed__39(0);
				((UnityEngine.Object)(object)obj).m_CachedPtr = (IntPtr)0;
				Coroutine coroutine = StartCoroutine(obj);
				root = (UnityEngine.Object)(object)obj;
			}
			if (line == 6)
			{
				Pop("Cut02");
			}
			if (line == classmatesLine)
			{
				Pop("Cut03");
			}
			if (line == 10)
			{
				Pop("Cut1");
			}
			if (line == schoolOffLine)
			{
				_003COffInOrder_003Ed__41 obj2 = new _003COffInOrder_003Ed__41(0);
				((UnityEngine.Object)(object)obj2).m_CachedPtr = (IntPtr)0;
				string[] array = new string[4] { "Cut1", "Cut03", "Cut02", "Cut01_Panel" };
				Coroutine coroutine2 = StartCoroutine(obj2);
				root = (UnityEngine.Object)(object)obj2;
			}
			if (line == roomLine)
			{
				Pop("Room");
				bool flag = ((Dictionary<object, object>)(object)_img).TryGetValue((object)"Room_Ytube", out object value);
				bool flag2 = !flag;
				root = (UnityEngine.Object)(object)"Room_Ytube";
				if (!flag2)
				{
					GameObject gameObject = ((Component)value).gameObject;
					gameObject.SetActive(value: true);
					CanvasGroup component = ((Component)value).GetComponent<CanvasGroup>();
					bool flag3 = component == null;
					bool flag4 = !flag3;
					root = component;
					if (!flag4)
					{
						GameObject gameObject2 = ((Component)value).gameObject;
						CanvasGroup canvasGroup = gameObject2.AddComponent<CanvasGroup>();
						root = canvasGroup;
					}
					((CanvasGroup)root).blocksRaycasts = false;
					((CanvasGroup)root).alpha = 1f;
				}
			}
			if (line == 19)
			{
				Pop("Room_fap");
			}
			if (line == ytubeOffLine)
			{
				FadeOut("Room_Ytube", 0.2f);
			}
			if (line == arinLine)
			{
				_003CArinIn_003Ed__42 obj3 = new _003CArinIn_003Ed__42(0);
				((UnityEngine.Object)(object)obj3).m_CachedPtr = (IntPtr)0;
				Coroutine coroutine3 = StartCoroutine(obj3);
			}
			int[] array2 = darkenLines;
			nint num = 0;
			for (nint num2 = 0; num2 < array2.Length; num2 = num)
			{
				int[] array3 = darkenLines;
				if (line == array3[num])
				{
					float[] array4 = darkenAlpha;
					if (num < array4.Length)
					{
						IEnumerator routine = FadeImage(_black, array4[num], darkenTime);
						Tween(_black, routine);
					}
					root = _sound;
					if (_sound != null)
					{
						float[] array5 = bgmVolume;
						if (num < array5.Length)
						{
							IEnumerator routine2 = FadeBgm(_sound, array5[num], darkenTime);
							Tween(_sound, routine2);
						}
					}
				}
				array2 = darkenLines;
				num++;
			}
		}

		[IteratorStateMachine(typeof(_003CCanHit_003Ed__39))]
		private IEnumerator CanHit()
		{
			_003CCanHit_003Ed__39 obj = new _003CCanHit_003Ed__39(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CShake_003Ed__40))]
		private IEnumerator Shake(RectTransform rt, Vector2 home)
		{
			_003CShake_003Ed__40 obj = new _003CShake_003Ed__40(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.rt = rt;
			obj.home = home;
			return obj;
		}

		[IteratorStateMachine(typeof(_003COffInOrder_003Ed__41))]
		private IEnumerator OffInOrder(params string[] names)
		{
			_003COffInOrder_003Ed__41 obj = new _003COffInOrder_003Ed__41(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.names = names;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CArinIn_003Ed__42))]
		private IEnumerator ArinIn()
		{
			_003CArinIn_003Ed__42 obj = new _003CArinIn_003Ed__42(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe void Update()
		{
			//IL_005e: Invalid comparison between VT and I4
			//IL_006c: Expected VT, but got Ref
			//IL_0153: Expected Obj, but got I
			//IL_015c: Invalid comparison between VT and I4
			//IL_0221: Expected VT, but got Ref
			//IL_0221: Expected Obj, but got I
			//IL_023b: Expected VT, but got Ref
			//IL_023b: Expected Obj, but got I
			if (!_heartsOn)
			{
				return;
			}
			float time = Time.time;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			Vector2 vector = default;
			Vector2 anchoredPosition = default;
			Vector2 vector2 = default;
			Vector2 vector3 = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					bool flag = vector == (Vector2)(object)0;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag)
					{
						float num = time;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+2C]");
						float num2 = num / 0f;
						float num3 = num2 * (float)Math.PI;
						float num4 = num3 + num3;
						float num5 = num4;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+30]");
						float num6 = num5 + 0f;
						bool flag2 = ((List<Heart>.Enumerator*)(&enumerator))->MoveNext();
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+28]");
						float num7 = 0f * num6;
						float num8 = num7;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+24]");
						float num9 = num8 * 0f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+1C]");
						float num10 = 0f + num9;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+10]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+10]");
							((RectTransform)0).anchoredPosition = anchoredPosition;
							if (vector != (Vector2)(object)0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+30]");
								float num11 = 0f * 0.7f;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+2C]");
								float num12 = 0f * 1.3f;
								float num13 = time / num12;
								float num14 = num13 * (float)Math.PI;
								float num15 = num14 + num14;
								float num16 = num11 + num15;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+10]");
								if ((nint)0 == 0)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+10]");
								((Transform)0).localEulerAngles = (Vector3)(&vector2);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+2C]");
								float num17 = 0f * 0.5f;
								float num18 = time / num17;
								float num19 = num18 * (float)Math.PI;
								float num20 = num19 + num19;
								float num21 = num20;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+30]");
								float num22 = num21 + 0f;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v294 @ stack_-98 (UnityEngine.Vector2)+10]");
								((Transform)0).localScale = (Vector3)(&vector3);
								continue;
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				((List<Heart>.Enumerator*)(&enumerator))->Dispose();
				return;
			}
			throw new NullReferenceException();
		}

		private void Pop(string name)
		{
			if (((Dictionary<object, object>)(object)_img).TryGetValue((object)name, out object value))
			{
				GameObject gameObject = ((Component)value).gameObject;
				gameObject.SetActive(value: true);
				_003CPopIn_003Ed__47 obj = new _003CPopIn_003Ed__47(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.img = (Image)value;
				Tween((UnityEngine.Object)value, obj);
			}
		}

		private void Show(string name)
		{
			if (((Dictionary<object, object>)(object)_img).TryGetValue((object)name, out object value))
			{
				GameObject gameObject = ((Component)value).gameObject;
				gameObject.SetActive(value: true);
				CanvasGroup component = ((Component)value).GetComponent<CanvasGroup>();
				bool flag = component == null;
				bool flag2 = !flag;
				CanvasGroup canvasGroup = component;
				if (!flag2)
				{
					GameObject gameObject2 = ((Component)value).gameObject;
					CanvasGroup canvasGroup2 = gameObject2.AddComponent<CanvasGroup>();
					canvasGroup = canvasGroup2;
				}
				canvasGroup.blocksRaycasts = false;
				canvasGroup.alpha = 1f;
			}
		}

		private void FadeOut(string name, float time)
		{
			if (((Dictionary<object, object>)(object)_img).TryGetValue((object)name, out object value))
			{
				GameObject gameObject = ((Component)value).gameObject;
				if (gameObject.activeSelf)
				{
					_003CFadeGroup_003Ed__48 obj = new _003CFadeGroup_003Ed__48(0);
					obj._003C_003E1__state = 0;
					obj.img = (Image)value;
					obj.time = time;
					obj.to = 0f;
					obj.deactivate = true;
					Tween((UnityEngine.Object)value, obj);
				}
			}
		}

		[IteratorStateMachine(typeof(_003CPopIn_003Ed__47))]
		private IEnumerator PopIn(Image img)
		{
			_003CPopIn_003Ed__47 obj = new _003CPopIn_003Ed__47(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.img = img;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CFadeGroup_003Ed__48))]
		private IEnumerator FadeGroup(Image img, float to, float time, bool deactivate)
		{
			_003CFadeGroup_003Ed__48 obj = new _003CFadeGroup_003Ed__48(0);
			obj._003C_003E1__state = 0;
			obj.img = img;
			obj.to = to;
			obj.time = time;
			bool deactivate2 = default;
			obj.deactivate = deactivate2;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CFadeImage_003Ed__49))]
		private static IEnumerator FadeImage(Image img, float to, float time)
		{
			_003CFadeImage_003Ed__49 obj = new _003CFadeImage_003Ed__49(0);
			obj._003C_003E1__state = 0;
			obj.img = img;
			obj.to = to;
			obj.time = time;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CFadeBgm_003Ed__50))]
		private static IEnumerator FadeBgm(SoundManager sound, float to, float time)
		{
			_003CFadeBgm_003Ed__50 obj = new _003CFadeBgm_003Ed__50(0);
			obj._003C_003E1__state = 0;
			obj.sound = sound;
			obj.to = to;
			obj.time = time;
			return obj;
		}

		private void Tween(UnityEngine.Object target, IEnumerator routine)
		{
			if (((Dictionary<object, object>)(object)_tweens).TryGetValue((object)target, out object value) && value != null)
			{
				StopCoroutine((Coroutine)value);
			}
			Coroutine value2 = StartCoroutine(routine);
			((Dictionary<object, object>)(object)_tweens)[(object)target] = value2;
		}

		private void Hide(Image img)
		{
			CanvasGroup canvasGroup = Group(img);
			canvasGroup.alpha = 0f;
			GameObject gameObject = img.gameObject;
			gameObject.SetActive(value: false);
		}

		private static CanvasGroup Group(Image img)
		{
			if ((object)img != null)
			{
				CanvasGroup component = img.GetComponent<CanvasGroup>();
				bool flag = component == null;
				bool flag2 = !flag;
				CanvasGroup canvasGroup = component;
				if (!flag2)
				{
					GameObject gameObject = img.gameObject;
					if ((object)gameObject == null)
					{
						goto IL_009d;
					}
					CanvasGroup canvasGroup2 = gameObject.AddComponent<CanvasGroup>();
					canvasGroup = canvasGroup2;
				}
				if ((object)canvasGroup != null)
				{
					canvasGroup.blocksRaycasts = false;
					return canvasGroup;
				}
			}
			goto IL_009d;
			IL_009d:
			return (CanvasGroup)(object)new NullReferenceException();
		}

		private static void SetGroupAlpha(Image img, float a)
		{
			CanvasGroup canvasGroup = Group(img);
			canvasGroup.alpha = a;
		}

		private Vector2 Layout(string name)
		{
			//IL_004d: Expected VT, but got Obj
			if (_layout != null)
			{
				Vector2 result = default;
				if (_layout.TryGetValue(name, out var _))
				{
					return result;
				}
				return result;
			}
			NullReferenceException ex = new NullReferenceException();
			return (Vector2)ex;
		}

		private unsafe List<KeyValuePair<string, Rect>> LoadLayout()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0016: Expected Obj, but got I4
			//IL_001f: Expected Obj, but got I4
			//IL_004e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0053: Expected Obj, but got Unknown
			//IL_0181: Expected VT, but got Ref
			//IL_01a9: Expected Obj, but got I
			//IL_01b7: Expected VT, but got Ref
			//IL_01d5: Expected VT, but got Ref
			//IL_0206: Expected Obj, but got I
			//IL_0201: Expected native int or pointer, but got VT
			//IL_022e: Expected Obj, but got I
			//IL_02c5: Expected Obj, but got I
			//IL_026d: Expected VT, but got Ref
			//IL_029d: Unknown result type (might be due to invalid IL or missing references)
			//IL_02a2: Expected Obj, but got Unknown
			//IL_030f: Expected Obj, but got I
			//IL_031f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0324: Expected Obj, but got Unknown
			//IL_0347: Unknown result type (might be due to invalid IL or missing references)
			//IL_034c: Expected Obj, but got Unknown
			object obj2 = default;
			object obj = (object)(&obj2);
			List<KeyValuePair<string, Rect>> list = new List<KeyValuePair<string, Rect>>();
			(string, float, float, float, float)[] cutLayout = CutLayout;
			object obj3 = 0;
			object obj4 = 0;
			object obj7 = default;
			while (true)
			{
				if ((nint)obj4 < cutLayout.Length)
				{
					if ((nint)obj3 >= cutLayout.Length)
					{
						break;
					}
					object obj5 = obj3 * 2;
					object obj6 = obj3 + obj5;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					float num = (float)obj7 * 0.5f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					float num2 = 0f * 0.5f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+2C+v256 @ rcx_v10*8]");
					float num3 = 0f - num;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+28+v256 @ rcx_v10*8]");
					float num4 = 0f - num2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+20+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+20+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+20+v256 @ rcx_v10*8]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+20+v256 @ rcx_v10*8]");
					_ = 0;
					Rect value = (Rect)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-69]");
					_ = 0;
					Dictionary<string, Rect> layout = _layout;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+20+v256 @ rcx_v10*8]");
					((Dictionary<object, Rect>)(object)layout)[(object)0] = value;
					Rect value2 = (Rect)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 89));
					_ = 0;
					KeyValuePair<string, Rect> keyValuePair = (KeyValuePair<string, Rect>)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 41));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+30+v256 @ rcx_v10*8]");
					_ = 0;
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v70 @ rsi_v1 (System.ValueTuple`5<System.String, System.Single, System.Single, System.Single, System.Single>[])+20+v256 @ rcx_v10*8]");
					System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)keyValuePair, new KeyValuePair<string, Rect>((string)0, value2));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<System.String, UnityEngine.Rect>>)+1C]");
					_ = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<System.String, UnityEngine.Rect>>)+10]");
					object obj8 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<System.String, UnityEngine.Rect>>)+18]");
					nint num5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v258 @ rcx_v13+18]");
					if (num5 >= 0)
					{
						KeyValuePair<string, Rect> item = (KeyValuePair<string, Rect>)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73));
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-29]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-19]");
						_ = 0;
						list.AddWithResize(item);
						obj3++;
						obj4 = obj3;
						continue;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<System.String, UnityEngine.Rect>>)+18]");
					object obj9 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<System.String, UnityEngine.Rect>>)+18]");
					nint num6 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v258 @ rcx_v13+18]");
					if (num6 >= 0)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<System.String, UnityEngine.Rect>>)+18]");
					object obj10 = (nint)0 * (nint)2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<System.String, UnityEngine.Rect>>)+18]");
					object obj11 = 0 + obj10;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-29]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v10 @ rbp_v1-19]");
					_ = 0;
					obj3++;
					obj4 = obj3;
					continue;
				}
				return list;
			}
			return (List<KeyValuePair<string, Rect>>)(object)new IndexOutOfRangeException();
		}

		private Image Place(string name, RectTransform parent, Rect rect, Vector2 parentCenter)
		{
			string path = "OpeningCuts/" + name;
			Sprite sprite = Resources.Load<Sprite>(path);
			Image image;
			if (sprite != null)
			{
				image = NewImage(name, parent, sprite);
				if ((object)image != null)
				{
					RectTransform rectTransform = image.rectTransform;
					if ((object)rectTransform != null)
					{
						Vector2 vector = default;
						rectTransform.pivot = vector;
						rectTransform.anchorMax = vector;
						rectTransform.anchorMin = vector;
						rectTransform.sizeDelta = vector;
						rectTransform.anchoredPosition = vector;
						if (_img != null)
						{
							((Dictionary<object, object>)(object)_img)[(object)name] = image;
							goto IL_0160;
						}
					}
				}
				return (Image)(object)new NullReferenceException();
			}
			string message = "[OpeningCuts] Missing sprite Resources/OpeningCuts/" + name;
			Debug.LogWarning(message);
			image = null;
			goto IL_0160;
			IL_0160:
			return image;
		}

		private static float Frac(float v)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
			return v - v;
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
			//IL_024d: Expected I, but got Obj
			//IL_0256: Expected Obj, but got I4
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v14 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v14 (Il2CppClass<System.Type[]>)+40]");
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
					goto IL_027a;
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
							return (RectTransform)transform2;
						}
						goto IL_027a;
					}
				}
			}
			throw new NullReferenceException();
			IL_027a:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		private static Image NewImage(string name, Transform parent, Sprite sprite)
		{
			RectTransform rectTransform = NewRect(name, parent);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Image image = gameObject.AddComponent<Image>();
					if ((object)image != null)
					{
						image.sprite = sprite;
						image.raycastTarget = false;
						return image;
					}
				}
			}
			return (Image)(object)new NullReferenceException();
		}

		private unsafe static void SetAlpha(Image img, float a)
		{
			//IL_003b: Expected VT, but got Ref
			if (img != null)
			{
				Color color = img.color;
				object obj = default;
				img.color = (Color)(&obj);
			}
		}

		private static void Stretch(RectTransform rt)
		{
			Vector2 vector = default;
			rt.anchorMin = vector;
			rt.anchorMax = vector;
			rt.offsetMin = vector;
			rt.offsetMax = vector;
		}

		public OpeningCuts()
		{
			//IL_00e3: Expected VT, but got I4
			//IL_00f4: Expected VT, but got I4
			//IL_011f: Expected VT, but got I4
			//IL_0130: Expected VT, but got I4
			Color color = default;
			background = color;
			shakeTime = 0.25f;
			shakeAmount = 8f;
			canStart = (Vector2)1117388800;
			_ = 1116471296;
			canImpact = (Vector2)1115160576;
			_ = 3248488448L;
			canArcHeight = 40f;
			heartStagger = 0.05f;
			heartAmplitude = (Vector2)1090519040;
			_ = 1098907648;
			heartPeriod = (Vector2)1070386381;
			_ = 1076258406;
			heartTilt = 6f;
			heartPulse = 0.05f;
			_img = new Dictionary<string, Image>();
			_tweens = new Dictionary<UnityEngine.Object, Coroutine>();
			_hearts = new List<Heart>();
			_layout = new Dictionary<string, Rect>();
		}

		unsafe static OpeningCuts()
		{
			//IL_0008: Expected VT, but got Ref
			//IL_0096: Expected VT, but got Ref
			//IL_00bd: Expected native int or pointer, but got VT
			//IL_00ef: Expected VT, but got Ref
			//IL_0116: Expected native int or pointer, but got VT
			//IL_0148: Expected VT, but got Ref
			//IL_016f: Expected native int or pointer, but got VT
			//IL_01a1: Expected VT, but got Ref
			//IL_01c8: Expected native int or pointer, but got VT
			//IL_01fa: Expected VT, but got Ref
			//IL_0221: Expected native int or pointer, but got VT
			//IL_0254: Expected VT, but got I4
			//IL_0299: Expected VT, but got Ref
			//IL_02c0: Expected native int or pointer, but got VT
			//IL_02f2: Expected VT, but got Ref
			//IL_0319: Expected native int or pointer, but got VT
			//IL_034b: Expected VT, but got Ref
			//IL_0372: Expected native int or pointer, but got VT
			//IL_03a4: Expected VT, but got Ref
			//IL_03cb: Expected native int or pointer, but got VT
			//IL_03fd: Expected VT, but got Ref
			//IL_0424: Expected native int or pointer, but got VT
			//IL_0456: Expected VT, but got Ref
			//IL_047d: Expected native int or pointer, but got VT
			//IL_04af: Expected VT, but got Ref
			//IL_04d6: Expected native int or pointer, but got VT
			//IL_0508: Expected VT, but got Ref
			//IL_052f: Expected native int or pointer, but got VT
			//IL_0561: Expected VT, but got Ref
			//IL_0588: Expected native int or pointer, but got VT
			//IL_05ba: Expected VT, but got Ref
			//IL_05e1: Expected native int or pointer, but got VT
			//IL_0613: Expected VT, but got Ref
			//IL_063a: Expected native int or pointer, but got VT
			//IL_066c: Expected VT, but got Ref
			//IL_0693: Expected native int or pointer, but got VT
			(object, float, float, float, float) tuple2 = default;
			(object, float, float, float, float) tuple = ((object, float, float, float, float))(&tuple2);
			(string, float, float, float, float)[] cutLayout = new (string, float, float, float, float)[21];
			float item = default;
			float item2 = default;
			(object, float, float, float, float) tuple3 = ("Cut01_Panel", 47f, -153.5f, item, item2);
			_ = 0;
			_ = 0;
			(object, float, float, float, float) tuple4 = ("Cut01_Trail", 15.2f, -25.2f, item, item2);
			_ = 0;
			_ = 0;
			_ = 0;
			(object, float, float, float, float) tuple5 = ("Cut01_Can", -93.8f, -31f, item, item2);
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-80]");
			_ = 0;
			(object, float, float, float, float) tuple6 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 120));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple6, (ValueTuple<object, float, float, float, float>)("Cut02", 0f, 0f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-78]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-68]");
			_ = 0;
			(object, float, float, float, float) tuple7 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 96));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple7, (ValueTuple<object, float, float, float, float>)("Cut03", -559.2f, -4f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-50]");
			_ = 0;
			(object, float, float, float, float) tuple8 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 72));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple8, (ValueTuple<object, float, float, float, float>)("Cut1", 0f, 0f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-48]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-38]");
			_ = 0;
			(object, float, float, float, float) tuple9 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 48));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple9, (ValueTuple<object, float, float, float, float>)("Room", -47.2f, -14.8f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-20]");
			_ = 0;
			(object, float, float, float, float) tuple10 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 24));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple10, (ValueTuple<object, float, float, float, float>)("Room_Ytube", -104.2f, 80f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-18]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)-8]");
			_ = 0;
			_ = 0;
			tuple = ((object, float, float, float, float))0;
			tuple2 = ("Room_Fap", 0f, 0f, item, item2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+10]");
			_ = 0;
			(object, float, float, float, float) tuple11 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 24));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple11, (ValueTuple<object, float, float, float, float>)("Arin", 12.8f, 22.8f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+18]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+28]");
			_ = 0;
			(object, float, float, float, float) tuple12 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 48));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple12, (ValueTuple<object, float, float, float, float>)("Heart_00", -246.8f, 268f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+40]");
			_ = 0;
			(object, float, float, float, float) tuple13 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 72));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple13, (ValueTuple<object, float, float, float, float>)("Heart_01", 338.2f, 215f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+48]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+58]");
			_ = 0;
			(object, float, float, float, float) tuple14 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 96));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple14, (ValueTuple<object, float, float, float, float>)("Heart_02", -372f, 157f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+70]");
			_ = 0;
			(object, float, float, float, float) tuple15 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 120));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple15, (ValueTuple<object, float, float, float, float>)("Heart_03", 458.5f, 153.2f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+78]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+88]");
			_ = 0;
			(object, float, float, float, float) tuple16 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 144));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple16, (ValueTuple<object, float, float, float, float>)("Heart_04", 418f, 98f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+90]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+A0]");
			_ = 0;
			(object, float, float, float, float) tuple17 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 168));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple17, (ValueTuple<object, float, float, float, float>)("Heart_05", -375.2f, 5.5f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+A8]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+B8]");
			_ = 0;
			(object, float, float, float, float) tuple18 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 192));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple18, (ValueTuple<object, float, float, float, float>)("Heart_06", -421.8f, -25.2f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+C0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+D0]");
			_ = 0;
			(object, float, float, float, float) tuple19 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 216));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple19, (ValueTuple<object, float, float, float, float>)("Heart_07", -411.5f, -75.5f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+D8]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+E8]");
			_ = 0;
			(object, float, float, float, float) tuple20 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 240));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple20, (ValueTuple<object, float, float, float, float>)("Heart_08", 384.8f, -136f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+F0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+100]");
			_ = 0;
			(object, float, float, float, float) tuple21 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 264));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple21, (ValueTuple<object, float, float, float, float>)("Heart_09", 426.2f, -191f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+108]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+118]");
			_ = 0;
			(object, float, float, float, float) tuple22 = ((object, float, float, float, float))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 288));
			_ = 0;
			_ = 0;
			System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple22, (ValueTuple<object, float, float, float, float>)("Heart_10", -261.8f, -260f, item, item2));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+120]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`5<System.Object, System.Single, System.Single, System.Single, System.Single>)+130]");
			_ = 0;
			CutLayout = cutLayout;
		}
	}
}
