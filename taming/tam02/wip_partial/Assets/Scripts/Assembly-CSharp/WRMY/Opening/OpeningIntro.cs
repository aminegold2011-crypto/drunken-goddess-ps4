using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace WRMY.Opening
{
	public class OpeningIntro : MonoBehaviour
	{
		private class Segment
		{
			public Text text;

			public string full;
		}

		private class Row
		{
			public RectTransform rect;

			public CanvasGroup group;

			public readonly List<Segment> segments;

			public bool typed;

			public float height;

			public float targetY;

			public bool placed;

			public Row()
			{
				List<Segment> list = new List<Segment>();
				segments = list;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			}
		}

		private class ScreenDef
		{
			public int id;

			public bool fadeOut;

			public readonly List<List<string>> rows;

			public ScreenDef()
			{
				List<List<string>> list = new List<List<string>>();
				rows = list;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			}
		}

		[CompilerGenerated]
		private sealed class _003CClearScreen_003Ed__79 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public float fade;

			public OpeningIntro _003C_003E4__this;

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
			public _003CClearScreen_003Ed__79(int _003C_003E1__state)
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
				//IL_0082: Expected I4, but got I8
				//IL_008b: Expected Obj, but got I4
				//IL_0043: Expected F4, but got I4
				//IL_004c: Expected Obj, but got I4
				//IL_00de: Invalid comparison between Obj and F4
				//IL_0126: Expected Obj, but got I4
				//IL_01cc: Expected F4, but got I4
				//IL_0198: Expected Obj, but got I4
				//IL_02ed: Expected Obj, but got Ref
				//IL_03b5: Expected I4, but got Obj
				//IL_03b5: Expected Obj, but got I4
				//IL_0331: Expected Obj, but got I
				//IL_021f: Expected VT, but got Ref
				//IL_0268: Expected Obj, but got I
				OpeningIntro openingIntro = _003C_003E4__this;
				object obj;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (!(fade > 0f))
					{
						goto IL_027c;
					}
					_003Ct_003E5__2 = _003C_003E1__state;
					obj = 0;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_03ba;
					}
					_003C_003E1__state = -1;
					obj = 0;
				}
				if (!(fade > _003Ct_003E5__2))
				{
					goto IL_027c;
				}
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
				float num2 = deltaTime + _003Ct_003E5__2;
				float num3 = num2 / fade;
				bool flag = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num3);
				float num4 = (float)obj - num3;
				bool flag2 = num4 == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				object obj2 = flag4 & flag3;
				if (obj2 == null)
				{
					bool flag5 = num3 < 1f;
					float num5 = num3 - 1f;
					bool flag6 = num5 == 0f;
					bool flag7 = !flag5;
					bool flag8 = !flag6;
					object obj3 = flag8 & flag7;
					if (obj3 != null)
					{
						num3 = 1f;
					}
				}
				else
				{
					num3 = 0f;
				}
				float alpha = 1f - num3;
				bool flag9 = (object)_003C_003E4__this == null;
				_003CClearScreen_003Ed__79 obj4 = null;
				List<object>.Enumerator enumerator = default;
				object obj5 = default;
				if (!flag9)
				{
					bool flag10 = openingIntro._rows == null;
					obj4 = null;
					if (!flag10)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						while (true)
						{
							if (enumerator.MoveNext())
							{
								bool flag11 = obj5 == null;
								List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
								if (!flag11)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v453 @ stack_-48+18]");
									if ((nint)0 == 0)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v453 @ stack_-48+18]");
									((CanvasGroup)0).alpha = alpha;
									continue;
								}
								throw new NullReferenceException();
							}
							((List<Row>.Enumerator*)(&enumerator))->Dispose();
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
						throw new NullReferenceException();
					}
				}
				goto IL_03c8;
				IL_027c:
				bool flag12 = (object)_003C_003E4__this == null;
				obj4 = this;
				if (!flag12)
				{
					bool flag13 = openingIntro._rows == null;
					obj4 = this;
					if (!flag13)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						while (enumerator.MoveNext())
						{
							bool flag14 = obj5 == null;
							Component component = (Component)(&enumerator);
							if (!flag14)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v453 @ stack_-48+10]");
								if ((nint)0 != 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v453 @ stack_-48+10]");
									GameObject gameObject = ((Component)0).gameObject;
									UnityEngine.Object.Destroy(gameObject);
									continue;
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
						obj4 = (_003CClearScreen_003Ed__79)(object)openingIntro._rows;
						if (openingIntro._rows != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v221 @ rcx_v14 (WRMY.Opening.OpeningIntro+<ClearScreen>d__79)+1C]");
							_ = (nint)0 + (nint)1;
							obj4._003C_003E2__current = null;
							if ((nint)obj4._003C_003E2__current > 0)
							{
								Array.Clear((Array)obj4._003C_003E1__state, 0, (int)obj4._003C_003E2__current);
							}
							goto IL_03ba;
						}
					}
				}
				goto IL_03c8;
				IL_03ba:
				return false;
				IL_03c8:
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

		[CompilerGenerated]
		private sealed class _003CFade_003Ed__97 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CanvasGroup group;

			public float from;

			public float to;

			public float duration;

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
			public _003CFade_003Ed__97(int _003C_003E1__state)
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
				//IL_002e: Expected F4, but got I4
				//IL_0064: Expected I4, but got I8
				//IL_01fa: Expected I4, but got Obj
				//IL_0111: Expected F4, but got I4
				//IL_014d: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003Ct_003E5__2 = _003C_003E1__state;
				}
				else if (_003C_003E1__state != 1)
				{
					goto IL_01e6;
				}
				_003C_003E1__state = -1;
				if (duration > _003Ct_003E5__2)
				{
					float deltaTime = Time.deltaTime;
					float num = (_003Ct_003E5__2 = deltaTime + _003Ct_003E5__2) / duration;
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
					if ((object)group != null)
					{
						float num2 = to - from;
						float num3 = num2 * num;
						float alpha = num3 + from;
						group.alpha = alpha;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)group != null)
				{
					group.alpha = to;
					goto IL_01e6;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01e6:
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
		private sealed class _003CPlayLogo_003Ed__80 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public OpeningIntro _003C_003E4__this;

			private RectTransform _003Cpanel_003E5__2;

			private CanvasGroup _003Cgroup_003E5__3;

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
			public _003CPlayLogo_003Ed__80(int _003C_003E1__state)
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
				//IL_0152: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_010c: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_00b2: Expected I4, but got I8
				//IL_01fb: Expected VT, but got Ref
				//IL_006e: Expected I4, but got I8
				//IL_044d: Expected I4, but got Obj
				//IL_039e: Expected VT, but got Ref
				OpeningIntro openingIntro = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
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
								GameObject gameObject = _003Cpanel_003E5__2.gameObject;
								UnityEngine.Object.Destroy(gameObject);
							}
							return false;
						}
						_003C_003E1__state = -1;
						IEnumerator enumerator = Fade(_003Cgroup_003E5__3, 1f, 0f, openingIntro.logoFadeOut);
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 3;
					}
					else
					{
						_003C_003E1__state = -1;
						WaitForSeconds waitForSeconds = new WaitForSeconds(openingIntro.logoHold);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					RectTransform rectTransform = NewRect("Logo", openingIntro._ui);
					_003Cpanel_003E5__2 = rectTransform;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804BEF00");
					GameObject gameObject2 = _003Cpanel_003E5__2.gameObject;
					CanvasGroup canvasGroup = gameObject2.AddComponent<CanvasGroup>();
					_003Cgroup_003E5__3 = canvasGroup;
					_003Cgroup_003E5__3.alpha = 0f;
					_003Cgroup_003E5__3.blocksRaycasts = false;
					object obj3 = default;
					Image image = NewImage("White", _003Cpanel_003E5__2, (Color)(&obj3));
					RectTransform rectTransform2 = image.rectTransform;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804BEF00");
					string[] logoCodes = LogoCodes;
					int lang = openingIntro._lang;
					if (openingIntro._lang >= logoCodes.Length)
					{
						goto IL_043f;
					}
					string path = "OpeningIntro/Logo_" + logoCodes[lang];
					Sprite sprite = Resources.Load<Sprite>(path);
					bool flag2 = (object)sprite != null;
					Sprite sprite2 = sprite;
					if (!flag2)
					{
						string[] langCodes = LangCodes;
						int lang2 = openingIntro._lang;
						if (openingIntro._lang >= langCodes.Length)
						{
							goto IL_043f;
						}
						string path2 = "OpeningIntro/Logo_" + langCodes[lang2];
						Sprite sprite3 = Resources.Load<Sprite>(path2);
						bool flag3 = (object)sprite3 != null;
						sprite2 = sprite3;
						if (!flag3)
						{
							Sprite sprite4 = Resources.Load<Sprite>("OpeningIntro/Logo_KR");
							sprite2 = sprite4;
						}
					}
					if (sprite2 != null)
					{
						Image image2 = NewImage("Image", _003Cpanel_003E5__2, (Color)(&obj3));
						image2.sprite = sprite2;
						image2.SetNativeSize();
					}
					IEnumerator enumerator2 = Fade(_003Cgroup_003E5__3, 0f, 1f, openingIntro.logoFadeIn);
					_003C_003E2__current = enumerator2;
					_003C_003E1__state = 1;
				}
				return true;
				IL_043f:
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

		[CompilerGenerated]
		private sealed class _003CPlayVoiceLine_003Ed__81 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public OpeningIntro _003C_003E4__this;

			private string _003Ctext_003E5__2;

			private RectTransform _003Crt_003E5__3;

			private CanvasGroup _003Cgroup_003E5__4;

			private float _003CtargetAlpha_003E5__5;

			private float _003CfadeIn_003E5__6;

			private float _003CfadeOut_003E5__7;

			private float _003Cdrift_003E5__8;

			private float _003Clength_003E5__9;

			private float _003Ctotal_003E5__10;

			private float _003CbaseVolume_003E5__11;

			private AudioLowPassFilter _003ClowPass_003E5__12;

			private AudioReverbFilter _003Creverb_003E5__13;

			private float _003Ct_003E5__14;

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
			public _003CPlayVoiceLine_003Ed__81(int _003C_003E1__state)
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
				//IL_0dc4: Expected I4, but got I8
				//IL_0ea0: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_0096: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_0082: Expected I4, but got I8
				//IL_006e: Expected I4, but got I8
				//IL_0844: Expected F4, but got I4
				//IL_08d1: Expected F4, but got I4
				//IL_02cb: Expected I, but got Obj
				//IL_0a46: Expected F4, but got I4
				//IL_0375: Expected F4, but got I4
				//IL_0a82: Expected F4, but got I4
				OpeningIntro openingIntro = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				Vector2 vector = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this != null)
						{
							RectTransform rectTransform = NewRect("VoiceLine", openingIntro._ui);
							_003Crt_003E5__3 = rectTransform;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804BEF00");
							if ((object)_003Crt_003E5__3 != null)
							{
								GameObject gameObject = _003Crt_003E5__3.gameObject;
								if ((object)gameObject != null)
								{
									CanvasGroup canvasGroup = gameObject.AddComponent<CanvasGroup>();
									_003Cgroup_003E5__4 = canvasGroup;
									if ((object)_003Cgroup_003E5__4 != null)
									{
										_003Cgroup_003E5__4.alpha = 0f;
										if ((object)_003Cgroup_003E5__4 != null)
										{
											_003Cgroup_003E5__4.blocksRaycasts = false;
											Text text = _003C_003E4__this.NewText(_003Crt_003E5__3);
											if ((object)text != null)
											{
												text.fontSize = openingIntro.voiceFontSize;
												text.horizontalOverflow = HorizontalWrapMode.Wrap;
												RectTransform rectTransform2 = text.rectTransform;
												if ((object)rectTransform2 != null)
												{
													rectTransform2.sizeDelta = vector;
													bool flag2 = _003Ctext_003E5__2 == null;
													string text2 = "";
													if (!flag2)
													{
														text2 = _003Ctext_003E5__2;
													}
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6D40]");
													if ((nint)0 == 0)
													{
														_ = 1;
													}
													if (text2 != null)
													{
														string text3 = text2.Replace("#", "");
														nint num = (nint)text;
														text.text = text3;
														float num2 = ((!openingIntro.dreamyVoice) ? 1f : openingIntro.dreamTextAlpha);
														_003CtargetAlpha_003E5__5 = num2;
														float num3 = ((!openingIntro.dreamyVoice) ? 0.3f : openingIntro.dreamTextFadeIn);
														_003CfadeIn_003E5__6 = num3;
														float num4 = ((!openingIntro.dreamyVoice) ? 0.4f : openingIntro.dreamTextFadeOut);
														_003CfadeOut_003E5__7 = num4;
														float num5 = ((!openingIntro.dreamyVoice) ? 0f : openingIntro.dreamTextDrift);
														_003Cdrift_003E5__8 = num5;
														float num6;
														if (openingIntro.arinVoice != null)
														{
															if ((object)openingIntro.arinVoice == null)
															{
																goto IL_0e92;
															}
															num6 = openingIntro.arinVoice.length;
														}
														else
														{
															num6 = openingIntro.voiceFallbackSeconds;
														}
														float num7 = (_003Clength_003E5__9 = num6 + openingIntro.voiceHold) + _003CfadeOut_003E5__7;
														_003Ctotal_003E5__10 = num7;
														float num8;
														if (openingIntro._voice != null)
														{
															if ((object)openingIntro._voice == null)
															{
																goto IL_0e92;
															}
															num8 = openingIntro._voice.volume;
														}
														else
														{
															num8 = 1f;
														}
														_003CbaseVolume_003E5__11 = num8;
														_003ClowPass_003E5__12 = null;
														_003Creverb_003E5__13 = null;
														if (!(openingIntro.arinVoice != null) || !(openingIntro._voice != null))
														{
															goto IL_073c;
														}
														if (!openingIntro.dreamyVoice)
														{
															goto IL_0646;
														}
														if ((object)openingIntro._voice != null)
														{
															GameObject gameObject2 = openingIntro._voice.gameObject;
															if ((object)gameObject2 != null)
															{
																AudioLowPassFilter audioLowPassFilter = gameObject2.AddComponent<AudioLowPassFilter>();
																_003ClowPass_003E5__12 = audioLowPassFilter;
																if ((object)_003ClowPass_003E5__12 != null)
																{
																	_003ClowPass_003E5__12.cutoffFrequency = openingIntro.dreamCutoff;
																	if (!openingIntro.dreamReverb)
																	{
																		goto IL_0646;
																	}
																	if ((object)openingIntro._voice != null)
																	{
																		GameObject gameObject3 = openingIntro._voice.gameObject;
																		if ((object)gameObject3 != null)
																		{
																			AudioReverbFilter audioReverbFilter = gameObject3.AddComponent<AudioReverbFilter>();
																			_003Creverb_003E5__13 = audioReverbFilter;
																			if ((object)_003Creverb_003E5__13 != null)
																			{
																				_003Creverb_003E5__13.reverbPreset = AudioReverbPreset.Hallway;
																				goto IL_0646;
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
						goto IL_0e92;
					}
					object obj2 = obj - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_0ed7;
					}
					if ((nint)obj2 == 1)
					{
						_003C_003E1__state = -1;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0e92;
					}
					bool flag3 = !openingIntro.dreamyVoice;
					string key = "voice";
					if (!flag3)
					{
						key = "voice_dream";
					}
					string text4 = _003C_003E4__this.LoadLine(key);
					_003Ctext_003E5__2 = text4;
					if (!string.IsNullOrEmpty(_003Ctext_003E5__2) || openingIntro.arinVoice != null)
					{
						IEnumerator enumerator = _003C_003E4__this.Wait(openingIntro.voiceDelay);
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						goto IL_10d9;
					}
				}
				return false;
				IL_0cc1:
				if (_003ClowPass_003E5__12 != null)
				{
					UnityEngine.Object.Destroy(_003ClowPass_003E5__12);
				}
				if (_003Creverb_003E5__13 != null)
				{
					UnityEngine.Object.Destroy(_003Creverb_003E5__13);
				}
				if ((object)_003Crt_003E5__3 == null)
				{
					goto IL_0e92;
				}
				GameObject gameObject4 = _003Crt_003E5__3.gameObject;
				UnityEngine.Object.Destroy(gameObject4);
				IEnumerator enumerator2 = _003C_003E4__this.Wait(openingIntro.voiceAfter);
				_003C_003E2__current = enumerator2;
				_003C_003E1__state = 3;
				goto IL_10d9;
				IL_0b7d:
				_003C_003E2__current = null;
				_003C_003E1__state = 2;
				goto IL_10d9;
				IL_0646:
				if ((object)openingIntro._voice != null)
				{
					openingIntro._voice.Stop();
					if ((object)openingIntro._voice != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
						float num9 = ((!openingIntro.dreamyVoice) ? 1f : openingIntro.dreamVolume);
						if ((object)openingIntro._voice != null)
						{
							float volume = _003CbaseVolume_003E5__11 * num9;
							openingIntro._voice.volume = volume;
							if ((object)openingIntro._voice != null)
							{
								openingIntro._voice.Play();
								goto IL_073c;
							}
						}
					}
				}
				goto IL_0e92;
				IL_10d9:
				return true;
				IL_073c:
				_003Ct_003E5__14 = 0f;
				goto IL_0ed7;
				IL_0ed7:
				if (_003Ctotal_003E5__10 > _003Ct_003E5__14)
				{
					float deltaTime = Time.deltaTime;
					float num10 = (_003Ct_003E5__14 = deltaTime + _003Ct_003E5__14);
					float num11;
					if (_003CfadeIn_003E5__6 > num10)
					{
						num11 = num10 / _003CfadeIn_003E5__6;
					}
					else if (num10 > _003Clength_003E5__9)
					{
						float num12 = num10 - _003Clength_003E5__9;
						float num13 = num12 / _003CfadeOut_003E5__7;
						num11 = 1f - num13;
					}
					else
					{
						num11 = 1f;
					}
					if (!(0f > num11))
					{
						if (num11 > 1f)
						{
							num11 = 1f;
						}
					}
					else
					{
						num11 = 0f;
					}
					if ((object)_003Cgroup_003E5__4 != null)
					{
						float alpha = num11 * _003CtargetAlpha_003E5__5;
						_003Cgroup_003E5__4.alpha = alpha;
						float num14 = _003Ct_003E5__14 / _003Ctotal_003E5__10;
						if (!(0f > num14))
						{
							if (num14 > 1f)
							{
								num14 = 1f;
							}
						}
						else
						{
							num14 = 0f;
						}
						float num15 = num14 * _003Cdrift_003E5__8;
						if ((object)_003Crt_003E5__3 != null)
						{
							_003Crt_003E5__3.anchoredPosition = vector;
							if ((object)_003C_003E4__this != null)
							{
								if (!openingIntro.dreamyVoice || !(openingIntro._voice != null) || !(openingIntro.arinVoice != null))
								{
									goto IL_0b7d;
								}
								if ((object)openingIntro.arinVoice != null)
								{
									float length = openingIntro.arinVoice.length;
									float num16 = length - openingIntro.dreamEndSeconds;
									float num17 = _003Ct_003E5__14 - num16;
									float num18 = num17 / 0.3f;
									if (!(0f > num18))
									{
										if (num18 > 1f)
										{
											num18 = 1f;
										}
									}
									else
									{
										num18 = 0f;
									}
									if (!(0f > num18))
									{
										if (num18 > 1f)
										{
											num18 = 1f;
										}
									}
									else
									{
										num18 = 0f;
									}
									if ((object)openingIntro._voice != null)
									{
										float num19 = _003Ct_003E5__14 / openingIntro.dreamWaverPeriod;
										float num20 = num19 * (float)Math.PI;
										float num21 = num20 + num20;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
										float num22 = num21 * 0.5f;
										float num23 = openingIntro.dreamEndWaver - openingIntro.dreamWaver;
										float num24 = num22 + 0.5f;
										float num25 = num23 * num18;
										float num26 = num25 + openingIntro.dreamWaver;
										float num27 = num24 * num26;
										float num28 = 1f - num27;
										float num29 = openingIntro.dreamVolume * _003CbaseVolume_003E5__11;
										float volume2 = num28 * num29;
										openingIntro._voice.volume = volume2;
										goto IL_0b7d;
									}
								}
							}
						}
					}
				}
				else if ((object)_003C_003E4__this != null)
				{
					if (!(openingIntro._voice != null))
					{
						goto IL_0cc1;
					}
					if ((object)openingIntro._voice != null)
					{
						AudioClip clip = openingIntro._voice.clip;
						if (clip == openingIntro.arinVoice)
						{
							if ((object)openingIntro._voice == null)
							{
								goto IL_0e92;
							}
							openingIntro._voice.Stop();
						}
						if ((object)openingIntro._voice != null)
						{
							openingIntro._voice.volume = _003CbaseVolume_003E5__11;
							goto IL_0cc1;
						}
					}
				}
				goto IL_0e92;
				IL_0e92:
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
		private sealed class _003CRevealScreen_003Ed__77 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public OpeningIntro _003C_003E4__this;

			private int _003Cr_003E5__2;

			private Row _003Crow_003E5__3;

			private Segment _003Cseg_003E5__4;

			private string _003Cshown_003E5__5;

			private int _003Ci_003E5__6;

			private float _003Ct_003E5__7;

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
			public _003CRevealScreen_003Ed__77(int _003C_003E1__state)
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
				Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 53 Invalid \"Jump target not found in method: 0x1804C9992\"");
				return (byte)_003C_003E1__state != 0;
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
		private sealed class _003CRun_003Ed__76 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public OpeningIntro _003C_003E4__this;

			public Transform canvas;

			private List<ScreenDef> _003Cscreens_003E5__2;

			private int _003Ci_003E5__3;

			private ScreenDef _003Cscreen_003E5__4;

			private bool _003Clast_003E5__5;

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
			public _003CRun_003Ed__76(int _003C_003E1__state)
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
					if (_003C_003E1__state > 11)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ rdx_v1+4CB82C+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v60 @ rcx_v3 (should have been resolved before IL gen)");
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
		private sealed class _003CWait_003Ed__96 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public float seconds;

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
			public _003CWait_003Ed__96(int _003C_003E1__state)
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
				//IL_0098: Expected I4, but got I8
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (seconds > 0f)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(seconds);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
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
		private sealed class _003CWaitForAdvance_003Ed__78 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public OpeningIntro _003C_003E4__this;

			private float _003Ct_003E5__2;

			private bool _003Cshown_003E5__3;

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
			public _003CWaitForAdvance_003Ed__78(int _003C_003E1__state)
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
				//IL_0011: Expected F4, but got I4
				//IL_0053: Expected I4, but got I8
				//IL_02e0: Expected I4, but got Obj
				//IL_0220: Expected VT, but got Ref
				OpeningIntro openingIntro = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003Ct_003E5__2 = _003C_003E1__state;
					_003Cshown_003E5__3 = (byte)_003C_003E1__state != 0;
				}
				else if (_003C_003E1__state != 1)
				{
					goto IL_02cc;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = (_003Ct_003E5__2 = deltaTime + _003Ct_003E5__2);
				bool flag = _003Cshown_003E5__3;
				GameObject gameObject = null;
				if (flag)
				{
					goto IL_0179;
				}
				if ((object)_003C_003E4__this != null)
				{
					bool flag2 = num < openingIntro.markDelay;
					gameObject = null;
					if (flag2)
					{
						goto IL_015a;
					}
					_003Cshown_003E5__3 = true;
					if ((object)openingIntro._mark != null)
					{
						GameObject gameObject2 = openingIntro._mark.gameObject;
						if ((object)gameObject2 != null)
						{
							gameObject2.SetActive(value: true);
							gameObject = gameObject2;
							goto IL_015a;
						}
					}
				}
				goto IL_02d2;
				IL_02b4:
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
				IL_02d2:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_02cc:
				return false;
				IL_015a:
				if (_003Cshown_003E5__3)
				{
					goto IL_0179;
				}
				goto IL_02b4;
				IL_0179:
				if ((object)_003C_003E4__this != null)
				{
					float num2 = _003Ct_003E5__2 - openingIntro.markDelay;
					float num3 = num2 / openingIntro.markBlinkPeriod;
					float num4 = num3 * (float)Math.PI;
					float num5 = num4 + num4;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2F30");
					if ((object)openingIntro._mark != null)
					{
						Color color = default;
						openingIntro._mark.color = (Color)(&color);
						if (!_003Cshown_003E5__3 || (!Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space) && !Input.GetKeyDown(KeyCode.Return) && !Input.GetKeyDown(KeyCode.KeypadEnter)))
						{
							goto IL_02b4;
						}
						goto IL_02cc;
					}
				}
				goto IL_02d2;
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

		private const string CsvPath = "Localization/OpeningIntro";

		private const string ArtDir = "OpeningIntro/";

		private static readonly string[] LangCodes = new string[5] { "JP", "EN", "KR", "TC", "SC" };

		private static readonly string[] LogoCodes = new string[5] { "JP", "EN", "KR", "TW", "CN" };

		[Header("Text")]
		public int fontSize = 40;

		public Color textColor;

		public float rowGap;

		public float segmentGap;

		public float maxRowWidth;

		[Tooltip("Seconds per character for this intro only (the dialogue box has its own speed).")]
		public float charInterval;

		[Tooltip("Seconds per character by language: JP, EN, KR, TC, SC (0 or missing = Char Interval). English has about 3x the characters of the others, so it types faster to take about as long.")]
		public float[] charIntervalByLanguage;

		public float pauseTime;

		[Tooltip("Pause when typing reaches a line break (\\n in the CSV) before the next line")]
		public float lineBreakPause;

		[Tooltip("Line spacing of a sentence split into lines (\\n): 1 = lines touching, higher = more room between them")]
		public float multiLineSpacing;

		[Header("Typing sound (one short key click per character)")]
		[Tooltip("Key-click clips, one picked at random per character. Empty = every clip in Resources/OpeningTyping/.")]
		public AudioClip[] typeClips;

		[Tooltip("Volume of each clip above (same order; missing = 1): evens out clips recorded louder or softer.")]
		public float[] typeClipVolumes;

		[Range(0f, 1f)]
		public float typeVolume;

		[Range(0f, 0.3f)]
		public float typePitchJitter;

		[Tooltip("Shortest time between two clicks: characters typed faster than this (English) skip the sound")]
		public float typeMinGap;

		public float segmentFade;

		public float segmentDelay;

		public float rowDelay;

		[Tooltip("Out = fade: fade-out time of the screen, then a short black gap.")]
		public float clearFade;

		public float fadeGap;

		[Tooltip("Out = cut: the screen vanishes at once; black gap before the next screen.")]
		public float cutGap;

		public float startDelay;

		public float layoutSpeed;

		[Header("Next mark")]
		public Vector2 markSize;

		public float markY;

		public float markMinGap;

		public float markDelay;

		public float markBlinkPeriod;

		public Color markColor;

		[Header("Logo")]
		public float logoDelay;

		public float logoFadeIn;

		public float logoHold;

		public float logoFadeOut;

		public float afterLogo;

		[Header("Arin voice line (after the logo)")]
		[Tooltip("Arin: \"Do your best today too...\" Leave empty until the file is ready; the text still shows.")]
		public AudioClip arinVoice;

		[Tooltip("Muffled, half-heard version first (text with gaps, low-pass, quieter, wavering volume).")]
		public bool dreamyVoice;

		[Tooltip("Opening dialogue line that plays the clear voice again (-1 = never). 23 = Arin's smile + BGM.")]
		public int replayClearOnLine;

		public int voiceFontSize;

		public float voiceDelay;

		public float voiceFallbackSeconds;

		public float voiceHold;

		public float voiceAfter;

		[Header("Dreamy version")]
		[Range(0f, 1f)]
		public float dreamVolume;

		[Range(0f, 1f)]
		public float dreamWaver;

		public float dreamWaverPeriod;

		public float dreamEndSeconds;

		[Range(0f, 1f)]
		public float dreamEndWaver;

		public float dreamCutoff;

		public bool dreamReverb;

		[Range(0f, 1f)]
		public float dreamTextAlpha;

		public float dreamTextFadeIn;

		public float dreamTextFadeOut;

		public float dreamTextDrift;

		private Action _onDone;

		private AudioSource _voice;

		private Font _font;

		private int _lang;

		private RectTransform _ui;

		private RectTransform _root;

		private Image _mark;

		private readonly List<Row> _rows;

		private AudioSource _typeSource;

		private int _lastTypeClip;

		private bool _typeLoaded;

		private float _lastTypeTime;

		private float _lineHeight;

		private float CharInterval
		{
			get
			{
				if (charIntervalByLanguage != null)
				{
					float[] array = charIntervalByLanguage;
					if (_lang < array.Length)
					{
						int lang = _lang;
						if (array[lang] > 0f)
						{
							int lang2 = _lang;
							return array[lang2];
						}
					}
				}
				return charInterval;
			}
		}

		private void TypeSound()
		{
			//IL_02a9: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ae: Expected F4, but got Unknown
			//IL_0251: Expected Obj, but got I4
			//IL_025b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0260: Expected I4, but got Unknown
			if (!_typeLoaded)
			{
				if (typeClips != null)
				{
					AudioClip[] array = typeClips;
					if (array.Length != 0)
					{
						goto IL_006d;
					}
				}
				AudioClip[] array2 = Resources.LoadAll<AudioClip>("OpeningTyping");
				typeClips = array2;
			}
			goto IL_006d;
			IL_006d:
			bool flag = typeClips == null;
			_typeLoaded = true;
			if (flag)
			{
				return;
			}
			AudioClip[] array3 = typeClips;
			if (array3.Length == 0)
			{
				return;
			}
			if (!(_lastTypeTime < 0f))
			{
				float time = Time.time;
				float num = typeMinGap - 0.001f;
				float num2 = time - _lastTypeTime;
				if (num > num2)
				{
					return;
				}
			}
			float time2 = Time.time;
			_lastTypeTime = time2;
			if (_typeSource == null)
			{
				GameObject gameObject = base.gameObject;
				AudioSource typeSource = gameObject.AddComponent<AudioSource>();
				_typeSource = typeSource;
				_typeSource.playOnAwake = false;
				_typeSource.spatialBlend = 0f;
			}
			AudioClip[] array4 = typeClips;
			int num3 = UnityEngine.Random.Range(0, array4.Length);
			AudioClip[] array5 = typeClips;
			bool flag2 = array5.Length <= 1;
			int num4 = num3;
			if (!flag2)
			{
				bool flag3 = num3 != _lastTypeClip;
				num4 = num3;
				if (!flag3)
				{
					object obj = num3 + 1;
					int num5 = obj % array5.Length;
					num4 = num5;
				}
			}
			AudioClip[] array6 = typeClips;
			_lastTypeClip = num4;
			if (!(array6[num4] != null))
			{
				return;
			}
			float num6 = typePitchJitter;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
			float minInclusive = num6 ^ 0;
			float num7 = UnityEngine.Random.Range(minInclusive, typePitchJitter);
			float pitch = num7 + 1f;
			_typeSource.pitch = pitch;
			bool flag4 = typeClipVolumes == null;
			float num8 = 1f;
			if (!flag4)
			{
				float[] array7 = typeClipVolumes;
				bool flag5 = num4 >= array7.Length;
				num8 = 1f;
				if (!flag5)
				{
					num8 = array7[num4];
				}
			}
			AudioClip[] array8 = typeClips;
			float num9 = PlayerPrefs.GetFloat("SE", 0.5f);
			float num10 = num9 * typeVolume;
			float volumeScale = num10 * num8;
			_typeSource.PlayOneShot(array8[num4], volumeScale);
		}

		public void Play(Transform canvas, AudioSource voice, Action onDone)
		{
			_voice = voice;
			RectTransform ui = NewRect("OpeningIntro", canvas);
			_ui = ui;
			_ui.SetAsLastSibling();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804BEF00");
			_onDone = onDone;
			_003CRun_003Ed__76 obj = new _003CRun_003Ed__76(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.canvas = canvas;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CRun_003Ed__76))]
		private IEnumerator Run(Transform canvas)
		{
			_003CRun_003Ed__76 obj = new _003CRun_003Ed__76(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.canvas = canvas;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CRevealScreen_003Ed__77))]
		private IEnumerator RevealScreen()
		{
			_003CRevealScreen_003Ed__77 obj = new _003CRevealScreen_003Ed__77(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CWaitForAdvance_003Ed__78))]
		private IEnumerator WaitForAdvance()
		{
			_003CWaitForAdvance_003Ed__78 obj = new _003CWaitForAdvance_003Ed__78(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CClearScreen_003Ed__79))]
		private IEnumerator ClearScreen(float fade)
		{
			_003CClearScreen_003Ed__79 obj = new _003CClearScreen_003Ed__79(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.fade = fade;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CPlayLogo_003Ed__80))]
		private IEnumerator PlayLogo()
		{
			_003CPlayLogo_003Ed__80 obj = new _003CPlayLogo_003Ed__80(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CPlayVoiceLine_003Ed__81))]
		private IEnumerator PlayVoiceLine()
		{
			_003CPlayVoiceLine_003Ed__81 obj = new _003CPlayVoiceLine_003Ed__81(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public void OnDialogueLine(int lineNumber)
		{
			if (dreamyVoice && replayClearOnLine >= 0 && lineNumber == replayClearOnLine && arinVoice != null && _voice != null)
			{
				GameObject gameObject = base.gameObject;
				AudioSource audioSource = gameObject.AddComponent<AudioSource>();
				float volume = _voice.volume;
				audioSource.PlayOneShot(arinVoice, volume);
			}
		}

		public void PlayClearVoice()
		{
			if (arinVoice != null && _voice != null)
			{
				GameObject gameObject = base.gameObject;
				AudioSource audioSource = gameObject.AddComponent<AudioSource>();
				float volume = _voice.volume;
				audioSource.PlayOneShot(arinVoice, volume);
			}
		}

		private string LoadLine(string key)
		{
			TextAsset textAsset = Resources.Load<TextAsset>("Localization/OpeningIntro");
			if (!(textAsset != null))
			{
				goto IL_02c4;
			}
			if ((object)textAsset != null)
			{
				string text = textAsset.text;
				List<List<string>> list = LanguageManager.ParseCsv(text);
				if (list != null)
				{
					if (list._size == 0)
					{
						goto IL_02c4;
					}
					List<string> list2 = list[0];
					string[] langCodes = LangCodes;
					if (LangCodes != null)
					{
						int lang = _lang;
						if (list2 != null)
						{
							int index = ((List<object>)(object)list2).IndexOf((object)langCodes[lang]);
							int index2 = ((List<object>)(object)list2).IndexOf((object)"EN");
							for (int i = 1; i < list._size; i++)
							{
								List<string> list3 = list[i];
								if (list3 != null)
								{
									if (list3._size == 0)
									{
										continue;
									}
									List<string> list4 = list[i];
									if (list4 != null)
									{
										string text2 = list4[0];
										if (text2 != null)
										{
											string text3 = text2.Trim();
											if (text3 != key)
											{
												continue;
											}
											List<string> row = list[i];
											string text4 = Cell(row, index);
											bool flag = string.IsNullOrEmpty(text4);
											bool flag2 = !flag;
											string text5 = text4;
											if (!flag2)
											{
												List<string> row2 = list[i];
												string text6 = Cell(row2, index2);
												text5 = text6;
											}
											if (text5 != null)
											{
												return text5.Replace("\\n", "\n");
											}
										}
									}
								}
								goto IL_02e1;
							}
							goto IL_02c4;
						}
					}
				}
			}
			goto IL_02e1;
			IL_02e1:
			return (string)(object)new NullReferenceException();
			IL_02c4:
			return null;
		}

		private unsafe void BuildScreen(ScreenDef screen)
		{
			//IL_0043: Expected VT, but got I4
			//IL_0171: Expected Obj, but got F4
			//IL_06a1: Expected Obj, but got F4
			//IL_01ba: Expected F4, but got I4
			//IL_06c1: Expected Obj, but got F4
			//IL_0b5b: Expected Obj, but got F4
			//IL_0b65: Expected Obj, but got I4
			//IL_0b93: Expected Obj, but got F4
			//IL_01d7: Expected VT, but got Ref
			//IL_071f: Expected Obj, but got F4
			//IL_0750: Expected I, but got Obj
			//IL_0212: Expected VT, but got Obj
			//IL_0c2d: Expected Obj, but got I
			//IL_076d: Expected I, but got Obj
			//IL_05f4: Expected F4, but got VT
			//IL_0606: Expected VT, but got I4
			//IL_025b: Expected I, but got Obj
			//IL_0b13: Expected VT, but got I
			//IL_0278: Expected I, but got Obj
			//IL_07cd: Expected VT, but got F4
			//IL_0290: Expected Obj, but got F4
			//IL_02c7: Expected VT, but got Obj
			//IL_062b: Expected VT, but got Ref
			//IL_0633: Expected F4, but got VT
			//IL_0645: Expected VT, but got I4
			//IL_0453: Expected VT, but got Obj
			//IL_02e2: Expected F4, but got VT
			//IL_0317: Expected VT, but got Obj
			//IL_0837: Expected VT, but got F4
			//IL_097e: Expected VT, but got F4
			//IL_04ab: Expected VT, but got Obj
			//IL_033f: Expected Obj, but got F4
			//IL_088d: Expected Obj, but got F4
			//IL_04c6: Expected VT, but got F4
			//IL_04e9: Expected VT, but got F4
			//IL_0543: Expected VT, but got Obj
			//IL_0583: Expected VT, but got Obj
			//IL_05b6: Expected VT, but got F4
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = (List<object>.Enumerator)0;
			OpeningIntro openingIntro = this;
			List<object>.Enumerator enumerator2 = default;
			float num = default;
			float num4 = default;
			List<object>.Enumerator enumerator4 = default;
			List<object>.Enumerator enumerator5 = default;
			OpeningIntro openingIntro2 = default;
			float num12 = default;
			float num17 = default;
			while (true)
			{
				if (enumerator2.MoveNext())
				{
					Row row = new Row();
					List<Segment> segments = new List<Segment>();
					row.segments = segments;
					RectTransform rect = NewRect("Row", openingIntro._root);
					row.rect = rect;
					if ((object)row.rect == null)
					{
						break;
					}
					GameObject gameObject = row.rect.gameObject;
					if ((object)gameObject != null)
					{
						CanvasGroup canvasGroup = gameObject.AddComponent<CanvasGroup>();
						row.group = canvasGroup;
						bool flag = (object)row.group == null;
						Component component = row.group;
						if (!flag)
						{
							row.group.blocksRaycasts = false;
							bool flag2 = num == 0f;
							component = row.group;
							if (!flag2)
							{
								float num16;
								if (!(row.typed = ((List<string>)num)._size == 1))
								{
									List<float> list = new List<float>();
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
									float num2 = 0f;
									while (enumerator.MoveNext())
									{
										bool flag3 = row == null;
										List<object>.Enumerator enumerator3 = (List<object>.Enumerator)(&enumerator);
										if (!flag3)
										{
											Text text = openingIntro.NewText(row.rect);
											bool flag4 = (object)text == null;
											enumerator3 = (List<object>.Enumerator)openingIntro;
											if (!flag4)
											{
												text.horizontalOverflow = HorizontalWrapMode.Overflow;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6D40]");
												bool flag5 = (nint)0 != 0;
												nint num3 = (nint)typeof(OpeningIntro);
												if (!flag5)
												{
													_ = 1;
													num3 = unchecked((nint)"");
												}
												bool flag6 = num4 == 0f;
												enumerator3 = (List<object>.Enumerator)num3;
												if (!flag6)
												{
													string text2 = ((string)num4).Replace("#", "");
													text.text = text2;
													float preferredWidth = text.preferredWidth;
													bool flag7 = list == null;
													enumerator3 = (List<object>.Enumerator)text;
													if (!flag7)
													{
														list.Add((float)enumerator4);
														num2 += (float)enumerator4;
														Segment segment = new Segment();
														bool flag8 = segment == null;
														enumerator3 = (List<object>.Enumerator)segment;
														if (!flag8)
														{
															segment.text = text;
															segment.full = (string)num4;
															row.segments.Add(segment);
															enumerator5 = enumerator4;
															openingIntro = openingIntro2;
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
									((List<string>.Enumerator*)(&enumerator))->Dispose();
									object obj = ((List<string>)num)._size - 1;
									float num5 = (float)obj * segmentGap;
									float num6 = num2 + num5;
									object obj2 = num6 ^ -0f;
									float num7 = (float)obj2 * 0.5f;
									bool flag9 = row == null;
									int num8 = 0;
									if (flag9)
									{
										throw new NullReferenceException();
									}
									while (true)
									{
										List<Segment> segments2 = row.segments;
										if (row.segments != null)
										{
											if (num8 >= segments2._size)
											{
												break;
											}
											Segment segment2 = row.segments[num8];
											if (segment2 != null)
											{
												if ((object)segment2.text != null)
												{
													RectTransform rectTransform = segment2.text.rectTransform;
													bool flag10 = list == null;
													List<object>.Enumerator enumerator3 = (List<object>.Enumerator)segment2.text;
													if (!flag10)
													{
														float num9 = list[num8];
														float num10 = openingIntro.LineHeight();
														float num11 = num9 + 4f;
														bool flag11 = (object)rectTransform == null;
														enumerator3 = (List<object>.Enumerator)openingIntro;
														if (!flag11)
														{
															rectTransform.sizeDelta = (Vector2)num12;
															float num13 = list[num8];
															rectTransform.anchoredPosition = (Vector2)num12;
															float num14 = list[num8];
															float num15 = openingIntro.segmentGap + num14;
															num7 += num15;
															bool flag12 = row.segments == null;
															enumerator3 = (List<object>.Enumerator)row.segments;
															if (!flag12)
															{
																Segment segment3 = row.segments[num8];
																bool flag13 = segment3 == null;
																enumerator3 = (List<object>.Enumerator)row.segments;
																if (!flag13)
																{
																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18049CD00");
																	num8++;
																	enumerator5 = (List<object>.Enumerator)num11;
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
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									float height = openingIntro.LineHeight();
									row.height = height;
									bool flag14 = !(num6 > openingIntro.maxRowWidth);
									num16 = (float)enumerator5;
									enumerator = enumerator4;
									List<object>.Enumerator enumerator6 = (List<object>.Enumerator)0;
									if (!flag14)
									{
										if ((object)row.rect == null)
										{
											throw new NullReferenceException();
										}
										row.rect.localScale = (Vector3)(&num17);
										num16 = (float)enumerator5;
										enumerator = enumerator4;
										enumerator6 = (List<object>.Enumerator)0;
									}
								}
								else
								{
									Text text3 = openingIntro.NewText(row.rect);
									bool flag15 = (object)text3 == null;
									component = openingIntro;
									if (flag15)
									{
										throw new NullReferenceException();
									}
									text3.horizontalOverflow = HorizontalWrapMode.Wrap;
									string text4 = ((List<string>)num)[0];
									bool flag16 = text4 == null;
									component = (Component)num;
									if (flag16)
									{
										throw new NullReferenceException();
									}
									if (text4.Contains("\n"))
									{
										text3.lineSpacing = openingIntro.multiLineSpacing;
									}
									string text5 = ((List<string>)num)[0];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6D40]");
									bool flag17 = (nint)0 != 0;
									nint num18 = (nint)typeof(OpeningIntro);
									if (!flag17)
									{
										_ = 1;
										num18 = unchecked((nint)"");
									}
									bool flag18 = text5 == null;
									component = (Component)num18;
									if (flag18)
									{
										throw new NullReferenceException();
									}
									string text6 = text5.Replace("#", "");
									RectTransform rectTransform2 = text3.rectTransform;
									bool flag19 = (object)rectTransform2 == null;
									component = text3;
									if (flag19)
									{
										throw new NullReferenceException();
									}
									rectTransform2.sizeDelta = (Vector2)num12;
									text3.text = text6;
									float preferredHeight = text3.preferredHeight;
									float num19 = openingIntro.LineHeight();
									bool flag20 = num12 > num19;
									num16 = num12;
									if (!flag20)
									{
										num16 = num19;
									}
									row.height = num16;
									RectTransform rectTransform3 = text3.rectTransform;
									bool flag21 = (object)rectTransform3 == null;
									component = text3;
									if (flag21)
									{
										throw new NullReferenceException();
									}
									rectTransform3.sizeDelta = (Vector2)num12;
									text3.text = "";
									Segment segment4 = new Segment();
									if (segment4 == null)
									{
										throw new NullReferenceException();
									}
									segment4.text = text3;
									string full = ((List<string>)num)[0];
									segment4.full = full;
									if (row.segments == null)
									{
										throw new NullReferenceException();
									}
									row.segments.Add(segment4);
									if (row == null)
									{
										throw new NullReferenceException();
									}
									openingIntro = openingIntro2;
								}
								if ((object)row.rect != null)
								{
									GameObject gameObject2 = row.rect.gameObject;
									if ((object)gameObject2 != null)
									{
										gameObject2.SetActive(value: false);
										if (openingIntro._rows != null)
										{
											openingIntro._rows.Add(row);
											enumerator5 = (List<object>.Enumerator)num16;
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
					throw new NullReferenceException();
				}
				((List<List<string>>.Enumerator*)(&enumerator2))->Dispose();
				return;
			}
			throw new NullReferenceException();
		}

		private void ShowRow(int index)
		{
			//IL_0050: Expected Obj, but got I4
			//IL_01b7: Expected F4, but got I4
			//IL_00a5: Expected F4, but got I4
			Row row = _rows[index];
			GameObject gameObject = row.rect.gameObject;
			gameObject.SetActive(value: true);
			object obj = index + 1;
			bool flag = (nint)obj <= 0;
			float num = 0f;
			int num2 = 0;
			if (!flag)
			{
				do
				{
					Row row2 = _rows[num2];
					float num3 = ((num2 <= 0) ? 0f : rowGap);
					float num4 = num3 + row2.height;
					num2++;
					num = 0f + num4;
				}
				while (num2 < (nint)obj);
			}
			float num5 = num * 0.5f;
			bool flag2 = (nint)obj <= 0;
			int num6 = 0;
			if (flag2)
			{
				return;
			}
			Vector2 anchoredPosition = default;
			do
			{
				Row row3 = _rows[num6];
				float num7 = row3.height * 0.5f;
				float targetY = num5 - num7;
				row3.targetY = targetY;
				float num8 = row3.height + rowGap;
				num5 -= num8;
				if (!row3.placed)
				{
					row3.rect.anchoredPosition = anchoredPosition;
					row3.placed = true;
				}
				num6++;
			}
			while (num6 < (nint)obj);
		}

		private void Relayout(int count)
		{
			//IL_0017: Expected F4, but got I4
			//IL_006c: Expected F4, but got I4
			if (count <= 0)
			{
				return;
			}
			int num = 0;
			float num2 = 0f;
			do
			{
				Row row = _rows[num];
				float num3 = ((num <= 0) ? 0f : rowGap);
				float num4 = num3 + row.height;
				num++;
				num2 += num4;
			}
			while (num < count);
			float num5 = num2 * 0.5f;
			int num6 = 0;
			Vector2 anchoredPosition = default;
			do
			{
				Row row2 = _rows[num6];
				float num7 = row2.height * 0.5f;
				float targetY = num5 - num7;
				row2.targetY = targetY;
				float num8 = row2.height + rowGap;
				num5 -= num8;
				if (!row2.placed)
				{
					row2.rect.anchoredPosition = anchoredPosition;
					row2.placed = true;
				}
				num6++;
			}
			while (num6 < count);
		}

		private unsafe void PlaceMark()
		{
			//IL_002e: Expected F4, but got I4
			//IL_004a: Expected VT, but got Ref
			if (_rows != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				float num = 0f;
				List<object>.Enumerator enumerator = default;
				object obj = default;
				while (enumerator.MoveNext())
				{
					bool flag = obj == null;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ stack_-60+34]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ stack_-60+2C]");
							float num2 = 0f * 0.5f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ stack_-60+30]");
							float num3 = 0f - num2;
							if (!(num3 > num))
							{
								num = num3;
							}
						}
						continue;
					}
					throw new NullReferenceException();
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
				if ((object)_mark != null)
				{
					RectTransform rectTransform = _mark.rectTransform;
					float num4 = num - markMinGap;
					if (!(num4 > markY) || (object)rectTransform != null)
					{
						Vector2 anchoredPosition = default;
						rectTransform.anchoredPosition = anchoredPosition;
						return;
					}
				}
			}
			throw new NullReferenceException();
		}

		private unsafe void Update()
		{
			//IL_021f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0224: Expected Obj, but got Unknown
			//IL_0040: Expected VT, but got Ref
			//IL_00a9: Expected Obj, but got I
			//IL_011d: Expected Obj, but got I4
			//IL_01ce: Expected Obj, but got I
			//IL_018f: Expected Obj, but got I4
			float deltaTime = Time.deltaTime;
			float num = layoutSpeed;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
			object obj = num ^ 0;
			float num2 = (float)obj * deltaTime;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3430");
			float num3 = 1f - num2;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			object obj2 = default;
			Vector2 anchoredPosition2 = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					bool flag = obj2 == null;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v135 @ stack_-60+34]");
						if ((nint)0 == 0)
						{
							continue;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v135 @ stack_-60+10]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v135 @ stack_-60+10]");
							Vector2 anchoredPosition = ((RectTransform)0).anchoredPosition;
							if (obj2 == null)
							{
								break;
							}
							bool flag2 = 0f < num3;
							float num4 = 0f - num3;
							bool flag3 = num4 == 0f;
							bool flag4 = !flag2;
							bool flag5 = !flag3;
							object obj3 = flag5 & flag4;
							if (obj3 == null)
							{
								bool flag6 = num3 < 1f;
								float num5 = num3 - 1f;
								bool flag7 = num5 == 0f;
								bool flag8 = !flag6;
								bool flag9 = !flag7;
								object obj4 = flag9 & flag8;
								if (obj4 != null)
								{
								}
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v135 @ stack_-60+10]");
							((RectTransform)0).anchoredPosition = anchoredPosition2;
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				((List<Row>.Enumerator*)(&enumerator))->Dispose();
				return;
			}
			throw new NullReferenceException();
		}

		private float LineHeight()
		{
			//IL_0063: Expected F4, but got I4
			if (!(_lineHeight > 0f))
			{
				Text text = NewText(_ui);
				text.text = "Ag";
				float preferredHeight = text.preferredHeight;
				float num = (float)fontSize * 1.2f;
				bool flag = !(0f < num);
				float lineHeight = 0f;
				if (!flag)
				{
					lineHeight = num;
				}
				_lineHeight = lineHeight;
				GameObject obj = text.gameObject;
				UnityEngine.Object.Destroy(obj);
				return _lineHeight;
			}
			return _lineHeight;
		}

		private List<ScreenDef> LoadScreens()
		{
			List<ScreenDef> list = new List<ScreenDef>();
			TextAsset textAsset = Resources.Load<TextAsset>("Localization/OpeningIntro");
			if (textAsset != null)
			{
				string text = textAsset.text;
				List<List<string>> list2 = LanguageManager.ParseCsv(text);
				if (list2._size != 0)
				{
					List<string> list3 = list2[0];
					string[] langCodes = LangCodes;
					int lang = _lang;
					if (_lang >= langCodes.Length)
					{
						goto IL_0544;
					}
					int index = ((List<object>)(object)list3).IndexOf((object)langCodes[lang]);
					int num = ((List<object>)(object)list3).IndexOf((object)"EN");
					int index2 = ((List<object>)(object)list3).IndexOf((object)"KR");
					int index3 = ((List<object>)(object)list3).IndexOf((object)"Out");
					int result = 0;
					string text2 = null;
					int i = 1;
					int index4 = num;
					List<List<string>> list4 = list2;
					ScreenDef screenDef = null;
					for (int num2 = 1; num2 < list4._size; i++, num2 = i)
					{
						List<string> list5 = list4[i];
						if (list5._size < 2)
						{
							continue;
						}
						string text3 = list5[0];
						string text4 = text3.Trim();
						if (text4.Length == 0)
						{
							continue;
						}
						string text5 = list5[1];
						string s = text5.Trim();
						if (!int.TryParse(s, out result))
						{
							continue;
						}
						string text6 = Cell(list5, index);
						bool flag = string.IsNullOrEmpty(text6);
						bool flag2 = !flag;
						string text7 = text6;
						if (!flag2)
						{
							string text8 = Cell(list5, index4);
							text7 = text8;
						}
						if (string.IsNullOrEmpty(text7))
						{
							string text9 = Cell(list5, index2);
							text7 = text9;
						}
						string text10 = text7.Replace("\\n", "\n");
						if (screenDef == null || screenDef.id != result)
						{
							ScreenDef screenDef2 = new ScreenDef();
							screenDef2.id = result;
							list.Add(screenDef2);
							text2 = null;
							screenDef = screenDef2;
						}
						string text11 = Cell(list5, index3);
						string text12 = text11.Trim();
						if (text12.Length > 0)
						{
							bool fadeOut = text12.Equals("fade", StringComparison.OrdinalIgnoreCase);
							screenDef.fadeOut = fadeOut;
						}
						string[] array = text4.Split('_');
						if (array.Length > 0)
						{
							string item;
							if (array[0] == text2 && text4.Contains("_"))
							{
								item = text10;
							}
							else
							{
								List<string> item2 = new List<string>();
								screenDef.rows.Add(item2);
								bool flag3 = text4.Contains("_");
								text2 = array[0];
								item = text10;
								if (!flag3)
								{
									text2 = null;
									item = text10;
								}
							}
							List<List<string>> rows = screenDef.rows;
							int index5 = rows._size - 1;
							List<string> list6 = screenDef.rows[index5];
							list6.Add(item);
							index4 = num;
							list4 = list2;
							continue;
						}
						goto IL_0544;
					}
				}
				return list;
			}
			Debug.LogError("[OpeningIntro] Missing Resources/Localization/OpeningIntro.csv");
			return list;
			IL_0544:
			return (List<ScreenDef>)(object)new IndexOutOfRangeException();
		}

		private static string Cell(List<string> row, int index)
		{
			if (index >= 0)
			{
				if (row == null)
				{
					return (string)(object)new NullReferenceException();
				}
				if (index < row._size)
				{
					return row[index];
				}
			}
			return "";
		}

		private static bool Pressed()
		{
			if (!Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space) && !Input.GetKeyDown(KeyCode.Return))
			{
				return Input.GetKeyDown(KeyCode.KeypadEnter);
			}
			return true;
		}

		private static string Clean(string s)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6D40]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (s != null)
			{
				return s.Replace("#", "");
			}
			return (string)(object)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CWait_003Ed__96))]
		private IEnumerator Wait(float seconds)
		{
			_003CWait_003Ed__96 obj = new _003CWait_003Ed__96(0);
			obj.seconds = seconds;
			obj._003C_003E1__state = 0;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CFade_003Ed__97))]
		private static IEnumerator Fade(CanvasGroup group, float from, float to, float duration)
		{
			_003CFade_003Ed__97 obj = new _003CFade_003Ed__97(0);
			obj._003C_003E1__state = 0;
			obj.group = group;
			obj.from = from;
			obj.to = to;
			obj.duration = duration;
			return obj;
		}

		private unsafe static void SetAlpha(Graphic g, float a)
		{
			//IL_001a: Expected VT, but got Ref
			Color color = g.color;
			object obj = default;
			g.color = (Color)(&obj);
		}

		private Font PickFont(Transform canvas)
		{
			//IL_0076: Expected Obj, but got I4
			//IL_007f: Expected Obj, but got I4
			//IL_0114: Unknown result type (might be due to invalid IL or missing references)
			//IL_0119: Expected Obj, but got Unknown
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont == null)
			{
				if ((object)canvas != null)
				{
					Text[] componentsInChildren = canvas.GetComponentsInChildren<Text>(includeInactive: true);
					bool flag = componentsInChildren == null;
					object obj = 0;
					object obj2 = 0;
					if (!flag)
					{
						while (true)
						{
							if ((nint)obj2 < componentsInChildren.Length)
							{
								if ((object)componentsInChildren[obj] == null)
								{
									break;
								}
								Font font = componentsInChildren[obj].font;
								if (font == null)
								{
									obj++;
									obj2 = obj;
									continue;
								}
								return componentsInChildren[obj].font;
							}
							return Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
						}
					}
				}
				return (Font)(object)new NullReferenceException();
			}
			return currentFont;
		}

		private unsafe Text NewText(Transform parent)
		{
			//IL_00b8: Expected VT, but got Ref
			RectTransform rectTransform = NewRect("Text", parent);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if ((object)text != null)
					{
						text.font = _font;
						text.fontSize = fontSize;
						object obj = default;
						text.color = (Color)(&obj);
						text.alignment = TextAnchor.MiddleCenter;
						text.verticalOverflow = VerticalWrapMode.Overflow;
						text.supportRichText = false;
						text.raycastTarget = false;
						return text;
					}
				}
			}
			return (Text)(object)new NullReferenceException();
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

		private unsafe static Image NewImage(string name, Transform parent, Color color)
		{
			//IL_0094: Expected VT, but got Ref
			RectTransform rectTransform = NewRect(name, parent);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Image image = gameObject.AddComponent<Image>();
					if ((object)image != null)
					{
						object obj = default;
						image.color = (Color)(&obj);
						image.raycastTarget = false;
						return image;
					}
				}
			}
			return (Image)(object)new NullReferenceException();
		}

		private static void Stretch(RectTransform rt)
		{
			Vector2 vector = default;
			rt.anchorMin = vector;
			rt.anchorMax = vector;
			rt.offsetMin = vector;
			rt.offsetMax = vector;
		}

		public OpeningIntro()
		{
			//IL_0256: Expected VT, but got I
			//IL_0017: Expected VT, but got I
			//IL_00bc: Expected VT, but got I4
			//IL_013f: Expected I4, but got I8
			//IL_0217: Expected I4, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
			textColor = (Color)0;
			rowGap = 32f;
			segmentGap = 44f;
			maxRowWidth = 1700f;
			charInterval = 0.08f;
			charIntervalByLanguage = new float[5] { 0.08f, 0.035f, 0.08f, 0.08f, 0.08f };
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45390]");
			markColor = (Color)0;
			pauseTime = 0.5f;
			lineBreakPause = 0.35f;
			multiLineSpacing = 1.4f;
			typeVolume = 0.6f;
			typePitchJitter = 0.06f;
			typeMinGap = 0.06f;
			segmentFade = 0.45f;
			segmentDelay = 0.6f;
			rowDelay = 0.1f;
			clearFade = 0.4f;
			fadeGap = 0.17f;
			cutGap = 0.07f;
			startDelay = 0.6f;
			layoutSpeed = 18f;
			markSize = (Vector2)1118437376;
			_ = 1112801280;
			markY = -155f;
			markMinGap = 70f;
			markDelay = 0.1f;
			markBlinkPeriod = 0.4f;
			logoDelay = 0.2f;
			logoFadeIn = 1f;
			logoHold = 1.5f;
			logoFadeOut = 0.8f;
			afterLogo = 1f;
			dreamyVoice = true;
			replayClearOnLine = -1;
			voiceFontSize = 44;
			voiceDelay = 0.4f;
			voiceFallbackSeconds = 3f;
			voiceHold = 0.4f;
			voiceAfter = 0.8f;
			dreamVolume = 0.45f;
			dreamWaver = 1f;
			dreamWaverPeriod = 1.4f;
			dreamEndSeconds = 1.6f;
			dreamEndWaver = 0.3f;
			dreamCutoff = 900f;
			dreamReverb = true;
			dreamTextAlpha = 0.75f;
			dreamTextFadeIn = 1f;
			dreamTextFadeOut = 1.2f;
			dreamTextDrift = 14f;
			_rows = new List<Row>();
			_lastTypeClip = -1;
			_lastTypeTime = -1f;
			_lineHeight = -1f;
		}
	}
}
