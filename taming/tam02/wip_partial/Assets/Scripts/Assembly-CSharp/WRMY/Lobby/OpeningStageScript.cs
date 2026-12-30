using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.CompilerServices;
using System.Text;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace WRMY.Lobby
{
	public static class OpeningStageScript
	{
		private class Row : Dictionary<string, string>
		{
			public Row()
				: base((IEqualityComparer<string>)StringComparer.OrdinalIgnoreCase)
			{
			}

			public string Get(string column)
			{
				bool flag = ((Dictionary<object, object>)(object)this).TryGetValue((object)column, out object _);
				bool flag2 = !flag;
				string result = "";
				if (!flag2)
				{
					result = null;
				}
				return result;
			}
		}

		private class StageSound
		{
			[CompilerGenerated]
			private sealed class _003CFade_003Ed__10 : IEnumerator<object>, IEnumerator, IDisposable
			{
				public int _003C_003E1__state;

				private object _003C_003E2__current;

				public StageSound _003C_003E4__this;

				public float volume;

				public float seconds;

				public bool stop;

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
				public _003CFade_003Ed__10(int _003C_003E1__state)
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
					//IL_00ed: Expected I4, but got I8
					//IL_02d5: Expected I4, but got Obj
					//IL_01c1: Expected F4, but got I4
					StageSound stageSound = _003C_003E4__this;
					float num2;
					float num3;
					if (_003C_003E1__state == 0)
					{
						_003C_003E1__state = -1;
						if (_003C_003E4__this != null && (object)stageSound._loop != null)
						{
							float num = stageSound._loop.volume;
							num2 = seconds;
							_003Cfrom_003E5__2 = num;
							_003Ct_003E5__3 = 0f;
							num3 = _003Ct_003E5__3;
							goto IL_013a;
						}
					}
					else
					{
						if (_003C_003E1__state != 1)
						{
							goto IL_02c1;
						}
						_003C_003E1__state = -1;
						float unscaledDeltaTime = Time.unscaledDeltaTime;
						num3 = (_003Ct_003E5__3 = unscaledDeltaTime + _003Ct_003E5__3);
						num2 = seconds;
						if (_003C_003E4__this != null)
						{
							goto IL_013a;
						}
					}
					goto IL_02c7;
					IL_02c1:
					return false;
					IL_02c7:
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
					IL_013a:
					if (num2 > num3)
					{
						float num4 = _003Ct_003E5__3 / seconds;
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
						if ((object)stageSound._loop != null)
						{
							float num5 = volume - _003Cfrom_003E5__2;
							float num6 = num5 * num4;
							float num7 = num6 + _003Cfrom_003E5__2;
							stageSound._loop.volume = num7;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
					else if ((object)stageSound._loop != null)
					{
						stageSound._loop.volume = volume;
						if (stop)
						{
							if ((object)stageSound._loop == null)
							{
								goto IL_02c7;
							}
							stageSound._loop.Stop();
						}
						stageSound._fade = null;
						goto IL_02c1;
					}
					goto IL_02c7;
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

			private readonly DialogueTrigger _trigger;

			private AudioSource _loop;

			private float _baseVolume = 1f;

			private Coroutine _fade;

			private bool _listening;

			public StageSound(DialogueTrigger trigger)
			{
				_trigger = trigger;
			}

			public void OneShot(string spec, string line)
			{
				//IL_012a: Expected F4, but got I4
				string text = spec.Trim();
				int num = text.LastIndexOf(':');
				bool flag = num <= 0;
				float volumeScale = 1f;
				string clipName = text;
				if (!flag)
				{
					int startIndex = num + 1;
					string s = text.Substring(startIndex);
					CultureInfo invariantCulture = CultureInfo.InvariantCulture;
					bool flag2 = float.TryParse(s, NumberStyles.Float, invariantCulture, out var result);
					bool flag3 = !flag2;
					volumeScale = 1f;
					clipName = text;
					if (!flag3)
					{
						if (!(0f > result))
						{
							bool flag4 = result > 1f;
							volumeScale = 1f;
							if (!flag4)
							{
								volumeScale = result;
							}
						}
						else
						{
							volumeScale = 0f;
						}
						string text2 = text.Substring(0, num);
						string text3 = text2.Trim();
						clipName = text3;
					}
				}
				AudioClip stageSound = _trigger.GetStageSound(clipName);
				if (stageSound != null)
				{
					AudioSource stageSESource = _trigger.StageSESource;
					if (stageSESource != null)
					{
						stageSESource.PlayOneShot(stageSound, volumeScale);
					}
				}
				else
				{
					Missing(clipName, line);
				}
			}

			public void Loop(string spec, string line)
			{
				//IL_02e6: Expected F4, but got I4
				string text = spec.Trim();
				float volume;
				float seconds;
				bool stop;
				if (!text.Equals("off", StringComparison.OrdinalIgnoreCase) && text != "-")
				{
					if (!text.EndsWith("%"))
					{
						AudioClip stageSound = _trigger.GetStageSound(text);
						if (stageSound != null)
						{
							if (_loop == null)
							{
								GameObject gameObject = _trigger.gameObject;
								AudioSource loop = gameObject.AddComponent<AudioSource>();
								_loop = loop;
								_loop.playOnAwake = false;
								_loop.loop = true;
							}
							AudioSource stageSESource = _trigger.StageSESource;
							float baseVolume = ((!(stageSESource != null)) ? 1f : stageSESource.volume);
							_baseVolume = baseVolume;
							if (_fade != null)
							{
								_trigger.StopCoroutine(_fade);
								_fade = null;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
							_loop.volume = _baseVolume;
							_loop.Play();
							if (!_listening)
							{
								Action<string> value = OnSpeaker;
								DialogueManager.SpeakerChanged += value;
								_listening = true;
							}
						}
						else
						{
							Missing(text, line);
						}
						return;
					}
					string s = text.TrimEnd('%');
					CultureInfo invariantCulture = CultureInfo.InvariantCulture;
					if (!float.TryParse(s, NumberStyles.Float, invariantCulture, out var result))
					{
						return;
					}
					float num = result * _baseVolume;
					volume = num / 100f;
					seconds = 0.5f;
					stop = false;
				}
				else
				{
					seconds = 0.5f;
					volume = 0f;
					stop = true;
				}
				FadeTo(volume, seconds, stop);
			}

			private void OnSpeaker(string speaker)
			{
				if (speaker == null)
				{
					Action<string> value = OnSpeaker;
					DialogueManager.SpeakerChanged -= value;
					_listening = false;
					if (_loop != null && _trigger != null)
					{
						FadeTo(0f, 0.5f, stop: true);
					}
				}
			}

			private void FadeTo(float volume, float seconds, bool stop)
			{
				if (_loop != null && _loop.isPlaying)
				{
					if (_fade != null)
					{
						_trigger.StopCoroutine(_fade);
					}
					_003CFade_003Ed__10 obj = new _003CFade_003Ed__10(0);
					obj._003C_003E1__state = 0;
					obj._003C_003E4__this = this;
					obj.volume = volume;
					obj.seconds = seconds;
					obj.stop = stop;
					Coroutine fade = _trigger.StartCoroutine(obj);
					_fade = fade;
				}
			}

			[IteratorStateMachine(typeof(_003CFade_003Ed__10))]
			private IEnumerator Fade(float volume, float seconds, bool stop)
			{
				_003CFade_003Ed__10 obj = new _003CFade_003Ed__10(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.volume = volume;
				obj.seconds = seconds;
				obj.stop = stop;
				return obj;
			}

			private static void Missing(string clipName, string line)
			{
				string message = "[OpeningStage] No clip \"" + clipName + "\" in DialogueTrigger > Stage Sounds (line " + line + ")";
				Debug.LogWarning(message);
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass1_0
		{
			public ArinStandingLook arinLook;

			public Dictionary<string, GameObject> members;

			public DialogueTrigger trigger;

			public RectTransform shakeTarget;

			public StageSound stage;

			public HashSet<string> shown;

			public Action<Row, string> apply;

			public List<KeyValuePair<Coroutine, Action>> pending;

			public Action<Row, string, float> runAfter;

			public Dictionary<string, Row> rows;

			public Action<Row, string> run;

			public Action<string> runTimed;

			public Action<int, int> onMark;

			public Action<int> onTyped;

			public Action<string> onSpeaker;

			public Action cancelPending;

			internal unsafe void _003CEvents_003Eb__0(Row row, string when)
			{
				//IL_004e: Expected VT, but got Ref
				//IL_0065: Expected Obj, but got F4
				//IL_00b0: Expected Obj, but got F4
				//IL_00fc: Expected Obj, but got F4
				//IL_03b7: Expected Obj, but got F4
				//IL_0365: Expected Obj, but got F4
				//IL_0268: Expected Obj, but got F4
				//IL_0a86: Expected Obj, but got Ref
				//IL_0a47: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a4c: Expected Obj, but got Unknown
				//IL_0aa1: Expected Obj, but got F4
				//IL_0ad3: Expected Obj, but got F4
				//IL_0b14: Expected Obj, but got F4
				//IL_0a0d: Unknown result type (might be due to invalid IL or missing references)
				//IL_0a12: Expected Obj, but got Unknown
				//IL_0b8f: Expected Obj, but got F4
				//IL_10a9: Expected Obj, but got F4
				//IL_0d60: Expected Obj, but got I4
				//IL_0d95: Expected Obj, but got I4
				//IL_12b1: Expected Obj, but got F4
				//IL_0e02: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e07: Expected Obj, but got Unknown
				//IL_0dd5: Expected Obj, but got F4
				//IL_0e78: Expected Obj, but got F4
				//IL_0d44: Expected Obj, but got F4
				//IL_0d4a: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d4f: Expected Obj, but got Unknown
				//IL_0e3f: Expected Obj, but got F4
				//IL_0cc9: Expected Obj, but got F4
				//IL_0d05: Unknown result type (might be due to invalid IL or missing references)
				//IL_0d0a: Expected Obj, but got Unknown
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
				Dictionary<object, object>.Enumerator enumerator = default;
				float num = default;
				Dictionary<object, object> dictionary = default;
				string line = default;
				Dictionary<object, object>.Enumerator enumerator3 = default;
				while (true)
				{
					if (enumerator.MoveNext())
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						bool flag = num == 0f;
						Dictionary<object, object>.Enumerator enumerator2 = (Dictionary<object, object>.Enumerator)(&enumerator);
						if (!flag)
						{
							if (((string)num).Length == 0)
							{
								continue;
							}
							if (num != 0f)
							{
								if (!((string)num).StartsWith("Face_", StringComparison.OrdinalIgnoreCase))
								{
									continue;
								}
								if (num != 0f)
								{
									string text = ((string)num).Substring(5);
									if (text != null)
									{
										if (!text.Equals("Arin", StringComparison.OrdinalIgnoreCase))
										{
											if (members == null)
											{
												throw new NullReferenceException();
											}
											StandingFace standingFace;
											if (((Dictionary<object, object>)(object)members).TryGetValue((object)text, out object value))
											{
												StandingFace component = ((GameObject)value).GetComponent<StandingFace>();
												standingFace = component;
											}
											else
											{
												standingFace = null;
											}
											if (standingFace == null)
											{
												string[] array = new string[5];
												if (array == null)
												{
													throw new NullReferenceException();
												}
												if (array.Length <= 0)
												{
													break;
												}
												array[0] = "[OpeningStage] No StandingFace for column ";
												if (array.Length <= 1)
												{
													throw new IndexOutOfRangeException();
												}
												array[1] = (string)num;
												if (array.Length <= 2)
												{
													throw new IndexOutOfRangeException();
												}
												array[2] = " (";
												if (array.Length <= 3)
												{
													throw new IndexOutOfRangeException();
												}
												array[3] = when;
												if (array.Length <= 4)
												{
													throw new IndexOutOfRangeException();
												}
												array[4] = ")";
												string message = string.Concat(array);
												Debug.LogWarning(message);
											}
											else
											{
												if ((object)standingFace == null)
												{
													throw new NullReferenceException();
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
												standingFace.SetFace((string)num);
											}
										}
										else if (arinLook != null)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
											ArinFaceScript.Apply(arinLook, (string)num);
										}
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
					((Dictionary<string, string>.Enumerator*)(&enumerator))->Dispose();
					bool flag2 = dictionary.TryGetValue("Arin_Wear", out var value2);
					bool flag3 = !flag2;
					object spec = "";
					if (!flag3)
					{
						spec = value2;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v167 @ rbx_v16 (System.Object)+10]");
					bool flag4 = (nint)0 <= (nint)0;
					Dictionary<object, object> dictionary2 = dictionary;
					if (!flag4)
					{
						if (arinLook != null)
						{
							IEnumerator routine = ApplyWear(arinLook, (string)spec, when);
							Coroutine coroutine = trigger.StartCoroutine(routine);
						}
						dictionary2 = dictionary;
					}
					bool flag5 = dictionary2.TryGetValue("Layers", out value2);
					bool flag6 = !flag5;
					object spec2 = "";
					if (!flag6)
					{
						spec2 = value2;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rbx_v19 (System.Object)+10]");
					if ((nint)0 > (nint)0)
					{
						ApplyLayers(members, (string)spec2, when);
						dictionary2 = dictionary;
					}
					bool flag7 = dictionary2.TryGetValue("Pic", out value2);
					bool flag8 = !flag7;
					object spec3 = "";
					if (!flag8)
					{
						spec3 = value2;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v168 @ rbx_v22 (System.Object)+10]");
					if ((nint)0 > (nint)0)
					{
						LobbyCuts lobbyCuts = LobbyCuts.Get(shakeTarget);
						if (lobbyCuts != null)
						{
							lobbyCuts.Run((string)spec3);
						}
						dictionary2 = dictionary;
					}
					bool flag9 = dictionary2.TryGetValue("Comic", out value2);
					bool flag10 = !flag9;
					object spec4 = "";
					if (!flag10)
					{
						spec4 = value2;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rbx_v25 (System.Object)+10]");
					if ((nint)0 > (nint)0)
					{
						ApplyComic(shakeTarget, (string)spec4, when);
						dictionary2 = dictionary;
					}
					bool flag11 = dictionary2.TryGetValue("Cut", out value2);
					bool flag12 = !flag11;
					string text2 = "";
					if (!flag12)
					{
						text2 = (string)value2;
					}
					if (text2.Length > 0 && int.TryParse(text2, out var result))
					{
						DialogueManager.CutCharsLeft = result;
					}
					bool flag13 = dictionary2.TryGetValue("Hold", out value2);
					bool flag14 = !flag13;
					object s = "";
					if (!flag14)
					{
						s = value2;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v177 @ rbx_v29 (System.Object)+10]");
					if ((nint)0 > (nint)0)
					{
						CultureInfo invariantCulture = CultureInfo.InvariantCulture;
						if (float.TryParse((string)s, NumberStyles.Float, invariantCulture, out var result2))
						{
							DialogueManager.HoldSeconds = result2;
						}
					}
					bool flag15 = dictionary2.TryGetValue("Effect", out value2);
					bool flag16 = !flag15;
					object spec5 = "";
					if (!flag16)
					{
						spec5 = value2;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v178 @ rbx_v32 (System.Object)+10]");
					if ((nint)0 > (nint)0)
					{
						ApplyEffect(trigger, shakeTarget, members, (string)spec5, line);
						dictionary2 = dictionary;
					}
					bool flag17 = dictionary2.TryGetValue("Loop", out value2);
					bool flag18 = !flag17;
					string text3 = "";
					if (!flag18)
					{
						text3 = (string)value2;
					}
					if (text3.Length > 0)
					{
						stage.Loop(text3, when);
					}
					bool flag19 = dictionary2.TryGetValue("SE", out value2);
					bool flag20 = !flag19;
					string text4 = "";
					if (!flag20)
					{
						text4 = (string)value2;
					}
					if (text4.Length > 0)
					{
						stage.OneShot(text4, when);
					}
					bool flag21 = dictionary2.TryGetValue("Cast", out var value3);
					bool flag22 = !flag21;
					object obj = "";
					if (!flag22)
					{
						obj = value3;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v548 @ rdi_v22 (System.Object)+10]");
					if ((nint)0 == 0)
					{
						return;
					}
					bool flag23 = ((string)obj).StartsWith("!");
					bool flag24 = ((string)obj).StartsWith(">");
					HashSet<string> hashSet = (HashSet<string>)(object)new HashSet<object>((IEqualityComparer<object>)(object)StringComparer.OrdinalIgnoreCase);
					string text5 = ((string)obj).TrimStart(new char[2] { '!', '>' });
					string[] array2 = text5.Split(new char[4] { ' ', ',', '+', '/' }, StringSplitOptions.RemoveEmptyEntries);
					StandingFace standingFace2 = null;
					HashSet<string> hashSet2 = hashSet;
					StandingFace standingFace3 = null;
					while ((nint)standingFace3 < array2.Length)
					{
						string text6 = array2[(object)standingFace2].TrimStart('!');
						if (!text6.Equals("none", StringComparison.OrdinalIgnoreCase) && text6 != "-")
						{
							if (!members.ContainsKey(text6))
							{
								string message2 = "[OpeningStage] Unknown cast name \"" + text6 + "\" (" + when + ")";
								Debug.LogWarning(message2);
								standingFace2 = (StandingFace)(standingFace2 + 1);
								hashSet2 = hashSet;
								standingFace3 = standingFace2;
								continue;
							}
							bool flag25 = hashSet2.Add(text6);
						}
						standingFace2 = (StandingFace)(standingFace2 + 1);
						standingFace3 = standingFace2;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
					StandingFace standingFace4 = null;
					while (true)
					{
						bool flag27;
						object obj3;
						if (enumerator3.MoveNext())
						{
							bool flag26 = hashSet == null;
							GameObject gameObject = (GameObject)(&enumerator3);
							if (!flag26)
							{
								flag27 = ((HashSet<object>)(object)hashSet).Contains((object)num);
								if (shown != null)
								{
									bool flag28 = ((HashSet<object>)(object)shown).Contains((object)num);
									if (flag27 == flag28)
									{
										continue;
									}
									string text7 = ((Row)(object)dictionary).Get("Effect");
									string value4 = (string)num + ":";
									if (text7 != null)
									{
										int num2 = text7.IndexOf(value4, StringComparison.OrdinalIgnoreCase);
										int sway = num2 >> 31;
										Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
										if (num != 0f)
										{
											Transform transform = ((GameObject)num).transform;
											bool flag29 = (object)transform == null;
											UnityEngine.Object obj2 = standingFace4;
											if (!flag29)
											{
												bool flag30 = (object)transform.GetType() != typeof(RectTransform);
												obj2 = standingFace4;
												if (!flag30)
												{
													obj2 = transform;
												}
											}
											string text8 = ((Row)(object)dictionary).Get("Effect");
											string value5 = (string)num + ":shake";
											if (text8 != null)
											{
												int num3 = text8.IndexOf(value5, StringComparison.OrdinalIgnoreCase);
												int num4 = num3 >> 31;
												int num5 = num4 ^ 1;
												bool flag31 = !flag24;
												if (!flag31)
												{
													flag31 = !flag27;
													if (!flag27)
													{
														if (obj2 != null && ViaFocus((RectTransform)obj2))
														{
															IEnumerator routine2 = Whoosh((GameObject)num, 0.3f);
															if ((object)trigger == null)
															{
																break;
															}
															Coroutine coroutine2 = trigger.StartCoroutine(routine2);
															obj3 = this + 56;
														}
														else
														{
															if ((object)trigger == null)
															{
																throw new NullReferenceException();
															}
															trigger.FadeCharacter((GameObject)num, fadeIn: false);
															obj3 = this + 56;
														}
														goto IL_0e15;
													}
												}
												object obj4 = !flag31;
												if (obj4 == null)
												{
													int num6 = (flag27 ? 1 : 0) & num5;
													bool flag32 = num6 == 0;
													object obj5 = !flag32;
													if (obj5 == null)
													{
														if ((object)trigger != null)
														{
															trigger.FadeCharacter((GameObject)num, flag27);
															standingFace4 = null;
															goto IL_0dfc;
														}
														throw new NullReferenceException();
													}
												}
												if (!flag23)
												{
													sway = 0;
												}
												Switch(trigger, (GameObject)num, flag27, (byte)sway != 0);
												standingFace4 = null;
												goto IL_0dfc;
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
						((Dictionary<string, GameObject>.Enumerator*)(&enumerator3))->Dispose();
						return;
						IL_0dfc:
						obj3 = this + 56;
						if (!flag27)
						{
							goto IL_0e15;
						}
						if (obj3 != null)
						{
							bool flag33 = ((HashSet<string>)obj3).Add((string)num);
							continue;
						}
						throw new NullReferenceException();
						IL_0e15:
						if (obj3 != null)
						{
							bool flag34 = ((HashSet<object>)obj3).Remove((object)num);
							standingFace4 = null;
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new IndexOutOfRangeException();
			}

			internal unsafe void _003CEvents_003Eb__1(Row row, string when, float wait)
			{
				//IL_00ec: Expected Obj, but got I
				//IL_0146: Expected Obj, but got I
				//IL_0166: Expected Obj, but got I
				//IL_012a: Expected VT, but got Ref
				if (0f < wait)
				{
					bool done = false;
					Action action = () =>
					{
						if (!done)
						{
							_003C_003Ec__DisplayClass1_0 obj6 = this;
							done = true;
							Action<Row, string> action3 = obj6.apply;
							string text = when;
							Row row2 = row;
							IntPtr method_code = ((Delegate)action3).method_code;
							IntPtr invoke_impl = ((Delegate)action3).invoke_impl;
							IntPtr method = ((Delegate)action3).method;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v56 @ rax_v2 (System.IntPtr) (should have been resolved before IL gen)");
						}
					};
					IEnumerator routine = Later(wait, action);
					Coroutine key = trigger.StartCoroutine(routine);
					KeyValuePair<Coroutine, Action> keyValuePair = new KeyValuePair<Coroutine, Action>(key, action);
					List<KeyValuePair<Coroutine, Action>> list = pending;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+1C]");
					_ = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+10]");
					object obj = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
					nint num = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v85 @ rdx_v13+18]");
					if (num >= 0)
					{
						object obj2 = default;
						list.AddWithResize((KeyValuePair<Coroutine, Action>)(&obj2));
						return;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
					object obj3 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
					object obj4 = (nint)0 + (nint)2;
					object obj5 = obj4 + obj4;
				}
				else
				{
					Action<Row, string> action2 = apply;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v95.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
			}

			internal void _003CEvents_003Eb__2(Row row, string when)
			{
				//IL_003c: Expected F4, but got I4
				string text = row.Get("Wait");
				bool flag = text.Length <= 0;
				float result = 0f;
				if (!flag)
				{
					CultureInfo invariantCulture = CultureInfo.InvariantCulture;
					bool flag2 = float.TryParse(text, NumberStyles.Float, invariantCulture, out result);
				}
				Action<Row, string, float> action = runAfter;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v68 @ rcx_v5 (System.Action`3<WRMY.Lobby.OpeningStageScript+Row, System.String, System.Single>)+18] (should have been resolved before IL gen)");
			}

			internal void _003CEvents_003Eb__3()
			{
				//IL_0068: Expected Obj, but got I
				//IL_00b5: Expected I, but got Obj
				//IL_00f4: Expected I, but got Obj
				//IL_0116: Expected I, but got Obj
				List<KeyValuePair<Coroutine, Action>> list = (List<KeyValuePair<Coroutine, Action>>)(object)new List<KeyValuePair<object, object>>((IEnumerable<KeyValuePair<object, object>>)pending);
				List<KeyValuePair<Coroutine, Action>> list2 = pending;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ r10_v1 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+1C]");
				_ = (nint)0 + (nint)1;
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ r10_v1 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
				if ((nint)0 > (nint)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ r10_v1 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+10]");
					nint num = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ r10_v1 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
					Array.Clear((Array)num, 0, 0);
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
				nint num2 = 0;
				List<KeyValuePair<Coroutine, Action>>.Enumerator enumerator = default;
				Coroutine coroutine = default;
				while (true)
				{
					if (enumerator.MoveNext())
					{
						bool flag = coroutine == null;
						Coroutine coroutine2 = coroutine;
						if (!flag)
						{
							nint num3 = (nint)typeof(UnityEngine.Object);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v263 @ rcx_v14 (Il2CppClass<UnityEngine.Object>)+E4]");
							bool flag2 = (nint)0 != 0;
							bool flag3 = trigger != null;
							bool flag4 = !flag3;
							num2 = unchecked((nint)null);
							if (!flag4)
							{
								trigger.StopCoroutine(coroutine);
								num2 = unchecked((nint)null);
							}
							coroutine2 = coroutine;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						if (coroutine2 == null)
						{
							break;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v213.m_CancellationTokenSource (System.Threading.CancellationTokenSource) (should have been resolved before IL gen)");
						continue;
					}
					enumerator.Dispose();
					return;
				}
				throw new NullReferenceException();
			}

			internal unsafe void _003CEvents_003Eb__4(string moment)
			{
				string text = moment + "@";
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
				Dictionary<object, object>.Enumerator enumerator = default;
				string text2 = default;
				while (true)
				{
					if (enumerator.MoveNext())
					{
						if (text2 != null)
						{
							if (text2.StartsWith(text))
							{
								if (text == null)
								{
									throw new NullReferenceException();
								}
								if (text2 == null)
								{
									break;
								}
								string s = text2.Substring(text.Length);
								CultureInfo invariantCulture = CultureInfo.InvariantCulture;
								bool flag = float.TryParse(s, NumberStyles.Float, invariantCulture, out var _);
								string text3 = (string)(object)runAfter;
								Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v347 @ rcx_v16 (System.String)+18] (should have been resolved before IL gen)");
							}
							continue;
						}
						throw new NullReferenceException();
					}
					((Dictionary<string, Row>.Enumerator*)(&enumerator))->Dispose();
					return;
				}
				throw new NullReferenceException();
			}

			internal void _003CEvents_003Eb__5(int line, int n)
			{
				int num = default;
				string text = num.ToString();
				int num2 = default;
				string text2 = num2.ToString();
				string key = text + "#" + text2;
				bool flag = ((Dictionary<object, object>)(object)rows).TryGetValue((object)key, out object _);
				bool flag2 = !flag;
				nint num3 = 0;
				if (!flag2)
				{
					Action<Row, string> action = run;
					num3 = ((Delegate)action).method;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v73.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
				Action<string> action2 = runTimed;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v74.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}

			internal void _003CEvents_003Eb__6(int line)
			{
				StopBoxShake();
				int num = default;
				string text = num.ToString();
				string key = text + "end";
				if (((Dictionary<object, object>)(object)rows).TryGetValue((object)key, out object _))
				{
					Action<Row, string> action = run;
					string text2 = num.ToString();
					string text3 = text2 + "end";
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v87.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
			}

			internal void _003CEvents_003Eb__7(string speaker)
			{
				if (speaker == null)
				{
					DialogueManager.PauseMarkReached -= onMark;
					DialogueManager.LineTyped -= onTyped;
					DialogueManager.SpeakerChanged -= onSpeaker;
					StopBoxShake();
					Transform transform2;
					if (shakeTarget != null)
					{
						Transform transform = shakeTarget.Find("Cuts");
						transform2 = transform;
					}
					else
					{
						transform2 = null;
					}
					if (transform2 != null)
					{
						LobbyCuts component = transform2.GetComponent<LobbyCuts>();
						component.HideAll();
					}
					HideComics(shakeTarget);
					ClearDark();
				}
			}

			internal void _003CEvents_003Eb__8(int line)
			{
				StopBoxShake();
				Action action = cancelPending;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v55.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				bool flag = shakeTarget != null;
				bool flag2 = !flag;
				UnityEngine.Object obj = null;
				if (!flag2)
				{
					Transform transform = shakeTarget.Find("Cuts");
					obj = transform;
				}
				if (obj != null)
				{
					LobbyCuts component = ((Component)obj).GetComponent<LobbyCuts>();
					component.FinishSequence();
				}
				int num = default;
				string key = num.ToString();
				if (((Dictionary<object, object>)(object)rows).TryGetValue((object)key, out object _))
				{
					Action<Row, string> action2 = run;
					string text = num.ToString();
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v96.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
				Action<string> action3 = runTimed;
				string text2 = num.ToString();
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v131.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		[CompilerGenerated]
		private sealed class _003CApplyWear_003Ed__13 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public string spec;

			public ArinStandingLook look;

			public string line;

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
			public _003CApplyWear_003Ed__13(int _003C_003E1__state)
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
				//IL_0080: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_006c: Expected I4, but got I8
				//IL_0658: Expected I4, but got Obj
				//IL_02a6: Expected Obj, but got I4
				//IL_031c: Expected Obj, but got I4
				//IL_03fa: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag && (nint)obj != 1)
					{
						goto IL_060e;
					}
					int num = _003C_003E7__wrap2 + 1;
					_003C_003E7__wrap2 = num;
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					char[] separator = new char[4] { ' ', ',', '+', '/' };
					string[] array = spec.Split(separator, StringSplitOptions.RemoveEmptyEntries);
					_003C_003E7__wrap1 = array;
					_003C_003E7__wrap2 = 0;
				}
				Vector2 slide = default;
				float seconds = default;
				while (true)
				{
					string[] array2 = _003C_003E7__wrap1;
					if (_003C_003E7__wrap2 < array2.Length)
					{
						string[] array3 = _003C_003E7__wrap1;
						int num2 = _003C_003E7__wrap2;
						if (_003C_003E7__wrap2 < array3.Length)
						{
							if (array3[num2].StartsWith("~"))
							{
								string s = array3[num2].Substring(1);
								CultureInfo invariantCulture = CultureInfo.InvariantCulture;
								if (!float.TryParse(s, NumberStyles.Float, invariantCulture, out var result) || !(result > 0f))
								{
									int num3 = _003C_003E7__wrap2 + 1;
									_003C_003E7__wrap2 = num3;
									continue;
								}
								WaitForSecondsRealtime waitForSecondsRealtime = new WaitForSecondsRealtime(result);
								_003C_003E2__current = waitForSecondsRealtime;
								_003C_003E1__state = 1;
								goto IL_0658;
							}
							if (!(look != null))
							{
								break;
							}
							bool flag2 = array3[num2].StartsWith("-");
							bool flag3 = (byte)((flag2 ? 1u : 0u) ^ 1u) != 0;
							string text = array3[num2].TrimStart('-');
							string[] array4 = text.Split(':');
							if (array4.Length > 0)
							{
								string text2 = array4[0].ToLowerInvariant();
								float num4 = Num(array4, 1, 0.45f);
								UnityEngine.Object obj2;
								Action<bool> set;
								if (text2 == "hat")
								{
									ArinStandingLook arinStandingLook = look;
									obj2 = arinStandingLook.hat;
									Action<bool> action = arinStandingLook.SetHat;
									object obj3 = 0;
									set = action;
								}
								else if (text2 == "mask")
								{
									ArinStandingLook arinStandingLook2 = look;
									obj2 = arinStandingLook2.mask;
									Action<bool> action2 = arinStandingLook2.SetMask;
									object obj3 = 0;
									set = action2;
								}
								else
								{
									if (text2 != "sunglasses" && text2 != "glasses")
									{
										string message = "[OpeningStage] Unknown Arin_Wear item \"" + array3[num2] + "\" on line " + line;
										Debug.LogWarning(message);
										int num5 = _003C_003E7__wrap2 + 1;
										_003C_003E7__wrap2 = num5;
										continue;
									}
									ArinStandingLook arinStandingLook3 = look;
									obj2 = arinStandingLook3.sunglasses;
									Action<bool> action3 = arinStandingLook3.SetSunglasses;
									object obj3 = 0;
									set = action3;
								}
								GameObject gameObject = look.gameObject;
								if (gameObject.activeInHierarchy && obj2 != null && 0f < num4)
								{
									GameObject gameObject2 = ((Component)obj2).gameObject;
									bool activeSelf = gameObject2.activeSelf;
									if (activeSelf != flag3)
									{
										IEnumerator enumerator = FadeWear((Image)obj2, set, flag3, slide, seconds);
										_003C_003E2__current = enumerator;
										_003C_003E1__state = 2;
										goto IL_0658;
									}
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v201 @ rsi_v8 (System.Action`1<System.Boolean>)+18] (should have been resolved before IL gen)");
								int num6 = _003C_003E7__wrap2 + 1;
								_003C_003E7__wrap2 = num6;
								continue;
							}
						}
						IndexOutOfRangeException ex = new IndexOutOfRangeException();
						return (byte)(int)ex != 0;
					}
					_003C_003E7__wrap1 = null;
					break;
					IL_0658:
					return true;
				}
				goto IL_060e;
				IL_060e:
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
		private sealed class _003CBoxShake_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform dialogueLayer;

			public float px;

			private float _003Cnext_003E5__2;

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
			public _003CBoxShake_003Ed__43(int _003C_003E1__state)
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
				//IL_0048: Expected I4, but got I8
				//IL_05b9: Expected I4, but got I8
				//IL_05f4: Unknown result type (might be due to invalid IL or missing references)
				//IL_05f9: Expected F4, but got Unknown
				//IL_061e: Unknown result type (might be due to invalid IL or missing references)
				//IL_0623: Expected F4, but got Unknown
				//IL_0688: Expected VT, but got Ref
				//IL_09d5: Expected I4, but got Obj
				//IL_00c2: Expected F4, but got Ref
				//IL_052d: Expected F4, but got Ref
				//IL_0549: Expected F4, but got Ref
				//IL_0551: Expected native int or pointer, but got F4
				//IL_0118: Expected I, but got Obj
				//IL_0a24: Expected I, but got Obj
				//IL_0213: Expected I, but got Obj
				//IL_0223: Expected Obj, but got I
				//IL_024f: Expected I, but got Obj
				//IL_01dd: Expected Obj, but got I
				//IL_01f4: Unknown result type (might be due to invalid IL or missing references)
				//IL_01f9: Expected Obj, but got Unknown
				//IL_0201: Unknown result type (might be due to invalid IL or missing references)
				//IL_0206: Expected Obj, but got Unknown
				//IL_0163: Unknown result type (might be due to invalid IL or missing references)
				//IL_0168: Expected Obj, but got Unknown
				//IL_0275: Expected Obj, but got I
				//IL_02a2: Expected I, but got Obj
				//IL_02ea: Expected I, but got Obj
				//IL_0a63: Expected I, but got Obj
				//IL_0a8e: Expected I, but got Obj
				//IL_0a97: Expected I, but got Obj
				//IL_08d9: Expected VT, but got Ref
				//IL_037c: Expected I, but got Obj
				//IL_03d1: Expected I, but got Obj
				//IL_03d9: Expected I, but got Obj
				//IL_0417: Expected Obj, but got I
				//IL_04ab: Expected Obj, but got I
				//IL_0479: Expected VT, but got Ref
				//IL_0487: Expected I, but got Obj
				//IL_04fb: Expected Obj, but got I
				//IL_0520: Expected I, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					List<RectTransform> boxParts = new List<RectTransform>();
					_boxParts = boxParts;
					List<Vector2> boxPos = new List<Vector2>();
					_boxPos = boxPos;
					List<Quaternion> boxRot = new List<Quaternion>();
					_boxRot = boxRot;
					Transform transform = dialogueLayer;
					if ((object)dialogueLayer == null)
					{
						goto IL_09c7;
					}
					IEnumerator enumerator = dialogueLayer.GetEnumerator();
					List<RectTransform> list = default;
					float num = (nint)(&list);
					object obj = default;
					UnityEngine.Object obj10 = default;
					object obj18 = default;
					while (true)
					{
						nint num3;
						object obj9;
						if (list != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							if (obj == null)
							{
								break;
							}
							bool flag = list == null;
							transform = null;
							if (flag)
							{
								goto IL_096c;
							}
							nint num2 = (nint)list;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v796 @ r10_v7 (Il2CppClass<System.Collections.Generic.List`1<UnityEngine.RectTransform>>)+12E]");
							if ((nint)0 >= (nint)0)
							{
								goto IL_018c;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v796 @ r10_v7 (Il2CppClass<System.Collections.Generic.List`1<UnityEngine.RectTransform>>)+B0]");
							num3 = 0;
							object obj2 = null;
							while (true)
							{
								object obj3 = obj2 + obj2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1095 @ r8_v24 (Il2CppMethodInfo)+v1031 @ rax_v105*8]");
								if (0 == (nint)typeof(IEnumerator))
								{
									break;
								}
								obj2++;
								object obj4 = obj2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v796 @ r10_v7 (Il2CppClass<System.Collections.Generic.List`1<UnityEngine.RectTransform>>)+12E]");
								if ((nint)obj4 < 0)
								{
									continue;
								}
								goto IL_018c;
							}
							object obj5 = obj2 + obj2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1095 @ r8_v24 (Il2CppMethodInfo)+8+v1088 @ rcx_v84*8]");
							object obj6 = (nint)0 + (nint)1;
							object obj7 = obj6 << 4;
							object obj8 = obj7 + 312;
							obj9 = obj8 + num2;
							goto IL_0a0c;
						}
						throw new NullReferenceException();
						IL_0a0c:
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1096 @ rdx_v37] (should have been resolved before IL gen)");
						nint num4 = (nint)typeof(Transform);
						nint num5 = (nint)obj10;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1114 @ rdx_v39 (Il2CppClass<UnityEngine.Transform>)+130]");
						object obj11 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v975 @ r8_v26 (Il2CppClass<UnityEngine.Object>)+130]");
						nint num6 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1114 @ rdx_v39 (Il2CppClass<UnityEngine.Transform>)+130]");
						bool flag2 = num6 < 0;
						nint num7 = (nint)typeof(Transform);
						Transform transform2 = (Transform)obj10;
						if (!flag2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v975 @ r8_v26 (Il2CppClass<UnityEngine.Object>)+C8]");
							object obj12 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1163 @ rax_v80+FFFFFFF8+v1129 @ rax_v79*8]");
							bool flag3 = 0 != (nint)typeof(Transform);
							num7 = (nint)typeof(Transform);
							transform2 = (Transform)obj10;
							if (!flag3)
							{
								string name = obj10.name;
								bool flag4 = name != "StandingCG";
								nint num8 = (nint)typeof(IEnumerator);
								transform = (Transform)(object)name;
								if (!flag4)
								{
									continue;
								}
								bool flag5 = (object)obj10.GetType() != typeof(RectTransform);
								UnityEngine.Object obj13 = null;
								if (!flag5)
								{
									obj13 = obj10;
								}
								bool flag6 = (object)obj13 == null;
								num8 = (nint)typeof(IEnumerator);
								transform = (Transform)(object)name;
								if (flag6)
								{
									continue;
								}
								bool flag7 = _boxParts == null;
								num5 = unchecked((nint)null);
								num7 = unchecked((nint)"StandingCG");
								UnityEngine.Object obj14 = obj10;
								if (!flag7)
								{
									_boxParts.Add((RectTransform)obj13);
									Vector2 anchoredPosition = ((RectTransform)obj13).anchoredPosition;
									bool flag8 = _boxPos == null;
									nint num9 = 0;
									num7 = unchecked((nint)null);
									obj14 = (UnityEngine.Object)(object)_boxPos;
									if (!flag8)
									{
										_boxPos.Add(anchoredPosition);
										obj14 = (UnityEngine.Object)(object)_boxRot;
										Quaternion localRotation = ((Transform)obj13).localRotation;
										bool flag9 = _boxRot == null;
										num9 = unchecked((nint)null);
										num7 = (nint)obj13;
										if (!flag9)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1146 @ rbx_v17 (UnityEngine.Object)+1C]");
											_ = (nint)0 + (nint)1;
											num7 = obj14.m_CachedPtr;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1146 @ rbx_v17 (UnityEngine.Object)+18]");
											transform = (Transform)0;
											bool flag10 = obj14.m_CachedPtr == (IntPtr)0;
											num9 = 0;
											if (!flag10)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1146 @ rbx_v17 (UnityEngine.Object)+18]");
												nint num10 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1145 @ rdx_v40 (Il2CppClass<UnityEngine.Transform>)+18]");
												if (num10 >= 0)
												{
													_boxRot.AddWithResize((Quaternion)(&num));
													num8 = (nint)typeof(IEnumerator);
													transform = (Transform)(object)_boxRot;
													continue;
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1146 @ rbx_v17 (UnityEngine.Object)+18]");
												object obj15 = (nint)0 + (nint)1;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1146 @ rbx_v17 (UnityEngine.Object)+18]");
												nint num11 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1145 @ rdx_v40 (Il2CppClass<UnityEngine.Transform>)+18]");
												bool flag11 = num11 >= 0;
												num9 = 0;
												if (!flag11)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1146 @ rbx_v17 (UnityEngine.Object)+18]");
													object obj16 = (nint)0 + (nint)2;
													object obj17 = obj16 + obj16;
													_ = localRotation.x;
													num8 = (nint)typeof(IEnumerator);
													continue;
												}
												throw new IndexOutOfRangeException();
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									num5 = num9;
									throw new NullReferenceException();
								}
								transform2 = (Transform)obj14;
								throw new NullReferenceException();
							}
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						goto IL_096c;
						IL_096c:
						throw new NullReferenceException();
						IL_018c:
						list.Add((RectTransform)(object)typeof(IEnumerator));
						num3 = 1;
						obj9 = obj18;
						goto IL_0a0c;
					}
					float num12 = (nint)(&list);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
					float num13 = (nint)(&list);
					float num14 = default;
					((float*)(nint)num13)->m_value = num14;
					if (num14 != 0f)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					}
					_003Cnext_003E5__2 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num15 = unscaledDeltaTime + _003Ct_003E5__3;
					_003Ct_003E5__3 = num15;
				}
				if (!(_003Ct_003E5__3 < _003Cnext_003E5__2))
				{
					float num16 = px;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
					float minInclusive = num16 ^ 0;
					float num17 = UnityEngine.Random.Range(minInclusive, px);
					float num18 = px;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
					float minInclusive2 = num18 ^ 0;
					float num19 = UnityEngine.Random.Range(minInclusive2, px);
					float num20 = UnityEngine.Random.Range(-1.2f, 1.2f);
					float num21 = num20 * px;
					float num22 = num21 / 7f;
					float num23 = num22 * ((float)Math.PI / 180f);
					Vector2 vector = default;
					Quaternion quaternion = Quaternion.Euler((Vector3)(&vector));
					int num24 = 0;
					Vector2 anchoredPosition2 = default;
					object obj19 = default;
					float num27 = default;
					object obj20 = default;
					float num40 = default;
					while (true)
					{
						List<RectTransform> boxParts2 = _boxParts;
						if (_boxParts == null)
						{
							break;
						}
						if (num24 < boxParts2._size)
						{
							if (_boxParts == null)
							{
								break;
							}
							RectTransform rectTransform = _boxParts[num24];
							if (rectTransform != null)
							{
								if (_boxParts == null)
								{
									break;
								}
								RectTransform rectTransform2 = _boxParts[num24];
								if (_boxPos == null)
								{
									break;
								}
								Vector2 vector2 = _boxPos[num24];
								if ((object)rectTransform2 == null)
								{
									break;
								}
								rectTransform2.anchoredPosition = anchoredPosition2;
								if (_boxParts == null)
								{
									break;
								}
								RectTransform rectTransform3 = _boxParts[num24];
								if (_boxRot == null)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
								float num25 = quaternion.x * (float)obj19;
								float num26 = (float)obj19 * num27;
								float num28 = num25 + num26;
								float num29 = (float)obj20 * num23;
								float num30 = num28 + num29;
								float num31 = num23 * (float)obj20;
								float num32 = num30 - num31;
								float num33 = num23 * (float)obj19;
								float num34 = (float)obj19 * num23;
								float num35 = num33 + num34;
								float num36 = quaternion.x * (float)obj20;
								float num37 = num35 + num36;
								float num38 = (float)obj20 * num27;
								float num39 = num37 - num38;
								if ((object)rectTransform3 == null)
								{
									break;
								}
								rectTransform3.localRotation = (Quaternion)(&num40);
							}
							num24++;
							continue;
						}
						goto IL_08f2;
					}
					goto IL_09c7;
				}
				goto IL_0aca;
				IL_0aca:
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
				IL_09c7:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_08f2:
				float num41 = _003Ct_003E5__3 + 1f / 30f;
				_003Cnext_003E5__2 = num41;
				goto IL_0aca;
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
		private sealed class _003CFadeDark_003Ed__28 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public float target;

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
			public _003CFadeDark_003Ed__28(int _003C_003E1__state)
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
				//IL_0077: Expected I4, but got I8
				//IL_0158: Expected I4, but got Obj
				//IL_0109: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_dark == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					_003Cfrom_003E5__2 = _dark.color.a;
					_003Ct_003E5__3 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0144;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__3;
					_003Ct_003E5__3 = num;
				}
				if (seconds > _003Ct_003E5__3 && _dark != null)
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
					float num3 = target - _003Cfrom_003E5__2;
					float num4 = num3 * num2;
					float num5 = num4 + _003Cfrom_003E5__2;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18049CD00");
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_darkAnim = null;
				if (_dark != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18049CD00");
					if (!(0f < target))
					{
						ClearDark();
					}
				}
				goto IL_0144;
				IL_0144:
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
		private sealed class _003CFadeWear_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Image img;

			public bool on;

			public Action<bool> set;

			public float seconds;

			public Vector2 slide;

			private RectTransform _003Crt_003E5__2;

			private CanvasGroup _003Cgroup_003E5__3;

			private Vector2 _003CbasePos_003E5__4;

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
			public _003CFadeWear_003Ed__14(int _003C_003E1__state)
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
				//IL_0207: Expected I4, but got I8
				//IL_03da: Expected I4, but got Obj
				//IL_01d1: Expected F4, but got I4
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)img != null)
					{
						GameObject gameObject = img.gameObject;
						if ((object)img != null)
						{
							RectTransform rectTransform = img.rectTransform;
							_003Crt_003E5__2 = rectTransform;
							if ((object)gameObject != null)
							{
								CanvasGroup component = gameObject.GetComponent<CanvasGroup>();
								_003Cgroup_003E5__3 = component;
								if (_003Cgroup_003E5__3 == null)
								{
									CanvasGroup canvasGroup = gameObject.AddComponent<CanvasGroup>();
									_003Cgroup_003E5__3 = canvasGroup;
								}
								if ((object)_003Crt_003E5__2 != null)
								{
									Vector2 anchoredPosition = _003Crt_003E5__2.anchoredPosition;
									bool flag = !on;
									_003CbasePos_003E5__4 = anchoredPosition;
									float num2 = default;
									float num = num2;
									if (flag)
									{
										goto IL_03fc;
									}
									if ((object)_003Cgroup_003E5__3 != null)
									{
										_003Cgroup_003E5__3.alpha = 0f;
										Action<bool> action = set;
										if (set != null)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v133 @ rcx_v26 (System.Action`1<System.Boolean>)+18] (should have been resolved before IL gen)");
											num = 0f;
											goto IL_03fc;
										}
									}
								}
							}
						}
					}
					goto IL_03cc;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_03be;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num3 = unscaledDeltaTime + _003Ct_003E5__5;
				_003Ct_003E5__5 = num3;
				goto IL_044f;
				IL_03be:
				return false;
				IL_03cc:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_03fc:
				_003Ct_003E5__5 = 0f;
				goto IL_044f;
				IL_044f:
				Vector2 anchoredPosition2 = default;
				if (seconds > _003Ct_003E5__5)
				{
					float num4 = _003Ct_003E5__5 / seconds;
					float num5 = num4 + num4;
					float num6 = num4 * num4;
					float num7 = 3f - num5;
					float num8 = num7 * num6;
					if (!on)
					{
						float num9 = 1f - num8;
						num8 = num9;
					}
					if ((object)_003Cgroup_003E5__3 != null)
					{
						_003Cgroup_003E5__3.alpha = num8;
						if ((object)_003Crt_003E5__2 != null)
						{
							_003Crt_003E5__2.anchoredPosition = anchoredPosition2;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else
				{
					if (!on)
					{
						Action<bool> action2 = set;
						if (set == null)
						{
							goto IL_03cc;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v135 @ rcx_v6 (System.Action`1<System.Boolean>)+18] (should have been resolved before IL gen)");
					}
					if ((object)_003Cgroup_003E5__3 != null)
					{
						_003Cgroup_003E5__3.alpha = 1f;
						if ((object)_003Crt_003E5__2 != null)
						{
							_003Crt_003E5__2.anchoredPosition = anchoredPosition2;
							goto IL_03be;
						}
					}
				}
				goto IL_03cc;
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
		private sealed class _003CJolt_003Ed__9 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform rt;

			public float seconds;

			public float px;

			private bool _003Cvia_003E5__2;

			private Vector2 _003CbasePos_003E5__3;

			private float _003Cnext_003E5__4;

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
			public _003CJolt_003Ed__9(int _003C_003E1__state)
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
				//IL_00d3: Expected I4, but got I8
				//IL_01ac: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (!(rt != null))
					{
						goto IL_0190;
					}
					bool flag = ViaFocus(rt);
					_003Cvia_003E5__2 = flag;
					if ((object)rt == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					Vector2 anchoredPosition = rt.anchoredPosition;
					_003CbasePos_003E5__3 = anchoredPosition;
					_003Cnext_003E5__4 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0190;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__5;
					_003Ct_003E5__5 = num;
				}
				Vector2 vector = default;
				if (seconds > _003Ct_003E5__5)
				{
					if (!(_003Ct_003E5__5 < _003Cnext_003E5__4))
					{
						Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
						Nudge(rt, vector, vector, _003Cvia_003E5__2);
						float num2 = _003Ct_003E5__5 + 0.025f;
						_003Cnext_003E5__4 = num2;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				Nudge(rt, vector, vector, _003Cvia_003E5__2);
				return false;
				IL_0190:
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
		private sealed class _003CLater_003Ed__2 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public float seconds;

			public Action action;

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
			public _003CLater_003Ed__2(int _003C_003E1__state)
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
				//IL_007f: Expected I4, but got I8
				//IL_00bb: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					WaitForSecondsRealtime waitForSecondsRealtime = new WaitForSecondsRealtime(seconds);
					_003C_003E2__current = waitForSecondsRealtime;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					Action action = this.action;
					_003C_003E1__state = -1;
					if (this.action == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v61.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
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
		private sealed class _003CShake_003Ed__47 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Transform root;

			public float strength;

			public float seconds;

			private float _003CmaxTilt_003E5__2;

			private Vector2 _003Coffset_003E5__3;

			private float _003Ctilt_003E5__4;

			private float _003Cnext_003E5__5;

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
			public _003CShake_003Ed__47(int _003C_003E1__state)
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
				//IL_004d: Expected I4, but got I8
				//IL_05ac: Expected I4, but got I8
				//IL_067f: Expected F4, but got I4
				//IL_0cb4: Expected VT, but got Ref
				//IL_0a6e: Expected I4, but got Obj
				//IL_0697: Unknown result type (might be due to invalid IL or missing references)
				//IL_069c: Expected Obj, but got Unknown
				//IL_06a6: Unknown result type (might be due to invalid IL or missing references)
				//IL_06ab: Expected Obj, but got Unknown
				//IL_06d3: Expected VT, but got F4
				//IL_06ea: Unknown result type (might be due to invalid IL or missing references)
				//IL_06ef: Expected F4, but got Unknown
				//IL_0526: Expected Obj, but got Ref
				//IL_0542: Expected Obj, but got Ref
				//IL_0c55: Expected I, but got Obj
				//IL_012d: Expected I, but got Obj
				//IL_0abd: Expected I, but got Obj
				//IL_0231: Expected I, but got Obj
				//IL_0241: Expected Obj, but got I
				//IL_026e: Expected I, but got Obj
				//IL_09fc: Expected Obj, but got I
				//IL_01fb: Expected Obj, but got I
				//IL_0212: Unknown result type (might be due to invalid IL or missing references)
				//IL_0217: Expected Obj, but got Unknown
				//IL_021f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0224: Expected I4, but got Unknown
				//IL_0294: Expected Obj, but got I
				//IL_02d2: Expected I, but got Obj
				//IL_0178: Unknown result type (might be due to invalid IL or missing references)
				//IL_017d: Expected Obj, but got Unknown
				//IL_07ba: Expected VT, but got Ref
				//IL_07ba: Expected VT, but got Ref
				//IL_0afa: Expected I, but got Obj
				//IL_07ee: Expected VT, but got Ref
				//IL_0331: Expected I, but got Obj
				//IL_0824: Expected VT, but got Ref
				//IL_0b43: Expected I, but got Obj
				//IL_086f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0874: Expected Obj, but got Unknown
				//IL_091a: Unknown result type (might be due to invalid IL or missing references)
				//IL_091f: Expected Obj, but got Unknown
				//IL_093b: Expected VT, but got Ref
				//IL_0953: Expected F4, but got Obj
				//IL_0382: Expected I, but got Obj
				//IL_038a: Expected I, but got Obj
				//IL_03a7: Expected VT, but got Ref
				//IL_03ce: Expected I, but got Obj
				//IL_03d6: Expected I, but got Obj
				//IL_03f2: Expected VT, but got Ref
				//IL_0461: Expected Obj, but got I
				//IL_04d3: Expected Obj, but got I
				//IL_04f3: Expected Obj, but got I
				//IL_0519: Expected I, but got Obj
				//IL_04a0: Expected VT, but got Ref
				//IL_04af: Expected I, but got Obj
				float num12 = default;
				object obj14 = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					List<Transform> shakeParts = new List<Transform>();
					_shakeParts = shakeParts;
					List<Vector3> shakePos = new List<Vector3>();
					_shakePos = shakePos;
					List<Vector3> shakeScale = new List<Vector3>();
					_shakeScale = shakeScale;
					List<Quaternion> shakeRot = new List<Quaternion>();
					_shakeRot = shakeRot;
					Transform transform = root;
					if ((object)root == null)
					{
						goto IL_0a60;
					}
					IEnumerator enumerator = root.GetEnumerator();
					string[] array = default;
					object obj = default;
					UnityEngine.Object obj9 = default;
					object obj13 = default;
					IntPtr cachedPtr = default;
					while (true)
					{
						int num3;
						nint num2;
						if (array != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							if (obj == null)
							{
								break;
							}
							bool flag = array == null;
							transform = null;
							if (flag)
							{
								goto IL_0a05;
							}
							nint num = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v971 @ r10_v8 (Il2CppClass<System.String[]>)+12E]");
							if ((nint)0 >= (nint)0)
							{
								goto IL_01a1;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v971 @ r10_v8 (Il2CppClass<System.String[]>)+B0]");
							num2 = 0;
							object obj2 = null;
							while (true)
							{
								object obj3 = obj2 + obj2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1392 @ r8_v27 (Il2CppMethodInfo)+v1226 @ rax_v135*8]");
								if (0 == (nint)typeof(IEnumerator))
								{
									break;
								}
								obj2++;
								object obj4 = obj2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v971 @ r10_v8 (Il2CppClass<System.String[]>)+12E]");
								if ((nint)obj4 < 0)
								{
									continue;
								}
								goto IL_01a1;
							}
							object obj5 = obj2 + obj2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1392 @ r8_v27 (Il2CppMethodInfo)+8+v1285 @ rcx_v106*8]");
							object obj6 = (nint)0 + (nint)1;
							object obj7 = obj6 << 4;
							object obj8 = obj7 + 312;
							num3 = (int)(obj8 + num);
							goto IL_0aa5;
						}
						throw new NullReferenceException();
						IL_0a05:
						throw new NullReferenceException();
						IL_01a1:
						int num4 = Array.IndexOf(array, (string)(object)typeof(IEnumerator));
						num2 = 1;
						num3 = num4;
						goto IL_0aa5;
						IL_0aa5:
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v1293.m_value (System.Int32) (should have been resolved before IL gen)");
						nint num5 = (nint)typeof(Transform);
						UnityEngine.Object obj10;
						if ((object)obj9 == null)
						{
							obj10 = null;
							goto IL_0add;
						}
						nint num6 = (nint)obj9;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1312 @ rdx_v42 (Il2CppClass<UnityEngine.Transform>)+130]");
						object obj11 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1333 @ r8_v42 (Il2CppClass<UnityEngine.Object>)+130]");
						nint num7 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1312 @ rdx_v42 (Il2CppClass<UnityEngine.Transform>)+130]");
						bool flag2 = num7 < 0;
						nint num8 = (nint)typeof(Transform);
						Transform array2 = (Transform)obj9;
						if (!flag2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1333 @ r8_v42 (Il2CppClass<UnityEngine.Object>)+C8]");
							object obj12 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1373 @ rax_v130+FFFFFFF8+v1334 @ rax_v129*8]");
							bool flag3 = 0 != (nint)typeof(Transform);
							num2 = num6;
							obj10 = obj9;
							num8 = (nint)typeof(Transform);
							array2 = (Transform)obj9;
							if (!flag3)
							{
								goto IL_0add;
							}
						}
						int num9 = Array.IndexOf((string[])(object)array2, (string)num8);
						goto IL_0a05;
						IL_0add:
						bool flag4 = (object)obj10 == null;
						num8 = (nint)typeof(Transform);
						if (!flag4)
						{
							string name = obj10.name;
							int num10 = Array.IndexOf((object[])ShakeSkip, (object)name);
							bool flag5 = num10 >= 0;
							nint num11 = (nint)typeof(IEnumerator);
							transform = (Transform)(object)ShakeSkip;
							if (!flag5)
							{
								bool flag6 = _shakeParts == null;
								num2 = 0;
								num8 = (nint)name;
								if (flag6)
								{
									throw new NullReferenceException();
								}
								_shakeParts.Add((Transform)obj10);
								Vector3 localPosition = ((Transform)obj10).localPosition;
								bool flag7 = _shakePos == null;
								num2 = unchecked((nint)null);
								num8 = (nint)obj10;
								if (flag7)
								{
									throw new NullReferenceException();
								}
								_shakePos.Add((Vector3)(&num12));
								Vector3 localScale = ((Transform)obj10).localScale;
								bool flag8 = _shakeScale == null;
								num2 = unchecked((nint)null);
								num8 = (nint)obj10;
								if (flag8)
								{
									throw new NullReferenceException();
								}
								_shakeScale.Add((Vector3)(&obj13));
								Transform shakeRot2 = (Transform)(object)_shakeRot;
								Quaternion localRotation = ((Transform)obj10).localRotation;
								bool flag9 = _shakeRot == null;
								num2 = 0;
								if (flag9)
								{
									num8 = cachedPtr;
									throw new NullReferenceException();
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v966 @ rdi_v19 (UnityEngine.Transform)+1C]");
								_ = (nint)0 + (nint)1;
								cachedPtr = ((UnityEngine.Object)shakeRot2).m_CachedPtr;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v966 @ rdi_v19 (UnityEngine.Transform)+18]");
								transform = (Transform)0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v966 @ rdi_v19 (UnityEngine.Transform)+18]");
								nint num13 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1650 @ rdx_v56 (Il2CppClass<UnityEngine.Transform>)+18]");
								if (num13 >= 0)
								{
									_shakeRot.AddWithResize((Quaternion)(&obj14));
									num11 = (nint)typeof(IEnumerator);
									transform = (Transform)(object)_shakeRot;
									continue;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v966 @ rdi_v19 (UnityEngine.Transform)+18]");
								object obj15 = (nint)0 + (nint)1;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v966 @ rdi_v19 (UnityEngine.Transform)+18]");
								object obj16 = (nint)0 + (nint)2;
								object obj17 = obj16 + obj16;
								_ = localRotation.x;
								num11 = (nint)typeof(IEnumerator);
							}
							continue;
						}
						array2 = (Transform)obj10;
						throw new NullReferenceException();
					}
					object obj18 = (object)(&array);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
					object obj19 = (object)(&array);
					object obj20 = default;
					obj19 = obj20;
					if (obj20 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					}
					float num14 = strength + strength;
					float num15 = num14 / 45f;
					_003CmaxTilt_003E5__2 = num15;
					nint num16 = (nint)typeof(Vector2);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v370 @ rax_v76 (Il2CppClass<UnityEngine.Vector2>)+B8]");
					nint num17 = 0;
					_003Coffset_003E5__3 = Vector2.zero;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v346 @ rcx_v69 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
					_ = 0;
					_003Ctilt_003E5__4 = 0f;
					_003Ct_003E5__6 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0999;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num18 = unscaledDeltaTime + _003Ct_003E5__6;
					_003Ct_003E5__6 = num18;
				}
				if (seconds > _003Ct_003E5__6)
				{
					float num19 = _003Ct_003E5__6 / seconds;
					float num20 = 1f - num19;
					float num21 = num20 * num20;
					float num22 = _003Ct_003E5__6 * 4f;
					float num23 = 1f - num22;
					if (!(0f > num23))
					{
						if (num23 > 1f)
						{
							num23 = 1f;
						}
					}
					else
					{
						num23 = 0f;
					}
					if (!(_003Ct_003E5__6 < _003Cnext_003E5__5))
					{
						Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
						object obj21 = insideUnitCircle * strength;
						object obj23 = default;
						object obj22 = obj23 * strength;
						float num24 = (float)obj21 * num21;
						float num25 = (float)obj22 * num21;
						_003Coffset_003E5__3 = (Vector2)num24;
						float num26 = _003CmaxTilt_003E5__2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
						float minInclusive = num26 ^ 0;
						float num27 = UnityEngine.Random.Range(minInclusive, _003CmaxTilt_003E5__2);
						float num28 = num27 * num21;
						_003Ctilt_003E5__4 = num28;
						float num29 = _003Ct_003E5__6 + 1f / 30f;
						_003Cnext_003E5__5 = num29;
					}
					float num30 = _003Ctilt_003E5__4 * ((float)Math.PI / 180f);
					Quaternion quaternion = Quaternion.Euler((Vector3)(&num12));
					float num31 = num30;
					object obj25 = default;
					object obj24 = obj25;
					int num32 = 0;
					float num33 = default;
					object obj26 = default;
					object obj27 = default;
					object obj28 = default;
					float num35 = default;
					object obj30 = default;
					object obj31 = default;
					while (true)
					{
						List<Transform> shakeParts2 = _shakeParts;
						if (_shakeParts == null)
						{
							break;
						}
						if (num32 >= shakeParts2._size)
						{
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
						if (_shakeParts == null)
						{
							break;
						}
						Transform transform2 = _shakeParts[num32];
						if (transform2 != null)
						{
							if (_shakePos == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181027790");
							Vector3 vector = (Quaternion)(&num33) * (Vector3)(&obj26);
							if ((object)transform2 == null)
							{
								break;
							}
							transform2.localPosition = (Vector3)(&obj27);
							if (_shakeScale == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181027790");
							transform2.localScale = (Vector3)(&obj28);
							if (_shakeRot == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
							float num34 = (float)obj25 * num35;
							object obj29 = obj25 * &obj30;
							float num36 = num34 + (float)obj29;
							float num37 = quaternion.x * (float)obj31;
							float num38 = num36 + num37;
							object obj32 = obj25 * obj14;
							float num39 = num38 - (float)obj32;
							float num40 = (float)obj25 * num35;
							float num41 = quaternion.x * (float)obj14;
							float num42 = num40 - num41;
							num31 = (float)obj25 * (float)obj31;
							float num43 = num42 - num31;
							obj24 = obj25 * &obj30;
							float num24 = num43 - (float)obj24;
							transform2.localRotation = (Quaternion)(&num33);
							obj28 = obj25;
							obj27 = obj25;
							num33 = (float)obj25;
							obj26 = obj25;
						}
						num32++;
					}
					goto IL_0a60;
				}
				_shake = null;
				StopShake();
				goto IL_0999;
				IL_0a60:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0999:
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
		private sealed class _003CSway_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform rt;

			public float seconds;

			public float px;

			private bool _003Cvia_003E5__2;

			private Vector2 _003CbasePos_003E5__3;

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
			public _003CSway_003Ed__7(int _003C_003E1__state)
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
				//IL_00dd: Expected I4, but got I8
				//IL_01d3: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (!(rt != null))
					{
						goto IL_01b7;
					}
					bool flag = ViaFocus(rt);
					RectTransform rectTransform = rt;
					_003Cvia_003E5__2 = flag;
					if ((object)rt == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					Vector2 anchoredPosition = rt.anchoredPosition;
					_003CbasePos_003E5__3 = anchoredPosition;
					_003Ct_003E5__4 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01b7;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__4;
					_003Ct_003E5__4 = num;
					RectTransform rectTransform = null;
				}
				Vector2 vector = default;
				if (seconds > _003Ct_003E5__4)
				{
					float num2 = _003Ct_003E5__4 / seconds;
					float num3 = num2 * (float)Math.PI;
					float num4 = num3 * 4f;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
					Nudge(rt, vector, vector, _003Cvia_003E5__2);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				Nudge(rt, vector, vector, _003Cvia_003E5__2);
				return false;
				IL_01b7:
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
		private sealed class _003CWhoosh_003Ed__4 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameObject go;

			public float seconds;

			private RectTransform _003Crt_003E5__2;

			private CanvasGroup _003Cgroup_003E5__3;

			private bool _003Cvia_003E5__4;

			private Vector2 _003CbasePos_003E5__5;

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
			public _003CWhoosh_003Ed__4(int _003C_003E1__state)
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
				//IL_021d: Expected I4, but got I8
				//IL_03b9: Expected I4, but got Obj
				Vector2 vector = default;
				Vector2 vector2 = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)go != null)
					{
						Transform transform = go.transform;
						if ((object)transform == null)
						{
							_003Crt_003E5__2 = null;
						}
						else
						{
							bool flag = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag)
							{
								transform2 = transform;
							}
							_003Crt_003E5__2 = (RectTransform)transform2;
							if ((object)transform.GetType() == typeof(RectTransform))
							{
								goto IL_0429;
							}
						}
						if ((object)go != null)
						{
							CanvasGroup component = go.GetComponent<CanvasGroup>();
							_003Cgroup_003E5__3 = component;
							if (_003Cgroup_003E5__3 == null)
							{
								if ((object)go == null)
								{
									goto IL_03ab;
								}
								CanvasGroup canvasGroup = go.AddComponent<CanvasGroup>();
								_003Cgroup_003E5__3 = canvasGroup;
							}
							bool flag2 = _003Crt_003E5__2 != null;
							if (flag2)
							{
								flag2 = ViaFocus(_003Crt_003E5__2);
							}
							_003Cvia_003E5__4 = flag2;
							if (_003Crt_003E5__2 != null)
							{
								if ((object)_003Crt_003E5__2 == null)
								{
									goto IL_03ab;
								}
								Vector2 anchoredPosition = _003Crt_003E5__2.anchoredPosition;
								vector = anchoredPosition;
							}
							else
							{
								vector = vector2;
							}
							goto IL_0429;
						}
					}
					goto IL_03ab;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_039d;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num = unscaledDeltaTime + _003Ct_003E5__6;
				_003Ct_003E5__6 = num;
				goto IL_047e;
				IL_047e:
				if (seconds > _003Ct_003E5__6)
				{
					float num2 = _003Ct_003E5__6 / seconds;
					if (_003Crt_003E5__2 != null)
					{
						Nudge(_003Crt_003E5__2, vector2, vector2, _003Cvia_003E5__4);
					}
					if ((object)_003Cgroup_003E5__3 != null)
					{
						float alpha = 1f - num2;
						_003Cgroup_003E5__3.alpha = alpha;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)go != null)
				{
					go.SetActive(value: false);
					if ((object)_003Cgroup_003E5__3 != null)
					{
						_003Cgroup_003E5__3.alpha = 1f;
						if (_003Crt_003E5__2 != null)
						{
							Nudge(_003Crt_003E5__2, vector2, vector2, _003Cvia_003E5__4);
						}
						goto IL_039d;
					}
				}
				goto IL_03ab;
				IL_039d:
				return false;
				IL_03ab:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0429:
				_003CbasePos_003E5__5 = vector;
				_003Ct_003E5__6 = 0f;
				goto IL_047e;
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
		private sealed class _003CZoom_003Ed__8 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform rt;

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
			public _003CZoom_003Ed__8(int _003C_003E1__state)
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
				//IL_0121: Expected I4, but got I8
				//IL_01b2: Expected F4, but got I4
				//IL_0212: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (!(rt != null))
					{
						goto IL_01fe;
					}
					if (!ViaFocus(rt))
					{
						if ((object)rt != null)
						{
							string name = rt.name;
							string message = "[OpeningStage] zoom works only for characters under StandingCG (" + name + ")";
							Debug.LogWarning(message);
							return false;
						}
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					float zoom = SpeakerFocus.GetZoom(rt);
					_003Cfrom_003E5__2 = zoom;
					_003Ct_003E5__3 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01fe;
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
					float num3 = to - _003Cfrom_003E5__2;
					float num4 = num3 * num2;
					float zoom2 = num4 + _003Cfrom_003E5__2;
					SpeakerFocus.SetZoom(rt, zoom2);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				SpeakerFocus.SetZoom(rt, to);
				goto IL_01fe;
				IL_01fe:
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

		private const float WearFade = 0.45f;

		private const string ComicDir = "ComicCuts/";

		private static Image _dark;

		private static bool _darkOwned;

		private static bool _blackWasActive;

		private static float _blackAlpha;

		private static Coroutine _darkAnim;

		private static MonoBehaviour _darkHost;

		private static readonly string[] ShakeSkip = new string[2] { "Black", "StageDark" };

		private static Coroutine _shake;

		private static MonoBehaviour _shakeHost;

		private static List<Transform> _shakeParts;

		private static List<Vector3> _shakePos;

		private static List<Vector3> _shakeScale;

		private static List<Quaternion> _shakeRot;

		private static Coroutine _boxShake;

		private static MonoBehaviour _boxHost;

		private static List<RectTransform> _boxParts;

		private static List<Vector2> _boxPos;

		private static List<Quaternion> _boxRot;

		public unsafe static Action<int> Events(string dialogueFile, DialogueTrigger trigger, Transform cgRoot, ArinStandingLook arinLook, GameObject arinSD)
		{
			//IL_07a3: Expected Obj, but got I4
			//IL_0737: Expected I, but got Obj
			//IL_00fd: Expected Obj, but got I4
			//IL_0103: Expected Obj, but got I
			//IL_0313: Expected Obj, but got Ref
			//IL_032f: Expected Obj, but got Ref
			//IL_0194: Expected I, but got Obj
			//IL_01ab: Expected Obj, but got Ref
			//IL_01c1: Expected I, but got Obj
			//IL_03ab: Expected Obj, but got Ref
			//IL_01ef: Expected Obj, but got I
			//IL_0215: Expected Obj, but got Ref
			//IL_0223: Expected I, but got Obj
			//IL_03e8: Expected Obj, but got I
			//IL_0249: Expected Obj, but got I
			//IL_0270: Expected Obj, but got Ref
			//IL_027e: Expected I, but got Obj
			//IL_044a: Expected Obj, but got Ref
			//IL_0450: Expected Obj, but got I
			//IL_02cf: Expected Obj, but got Ref
			//IL_02d4: Expected I, but got Obj
			//IL_0306: Expected Obj, but got I
			_003C_003Ec__DisplayClass1_0 CS_0024_003C_003E8__locals88 = new _003C_003Ec__DisplayClass1_0();
			bool flag = CS_0024_003C_003E8__locals88 == null;
			object obj = 0;
			Transform transform = cgRoot;
			UnityEngine.Object obj2 = null;
			ArinStandingLook arinStandingLook2 = default;
			ArinStandingLook arinStandingLook = arinStandingLook2;
			nint num2;
			if (!flag)
			{
				CS_0024_003C_003E8__locals88.arinLook = arinStandingLook2;
				CS_0024_003C_003E8__locals88.trigger = trigger;
				Dictionary<string, Row> rows = Load(dialogueFile);
				CS_0024_003C_003E8__locals88.rows = rows;
				if (CS_0024_003C_003E8__locals88.rows == null || !(CS_0024_003C_003E8__locals88.trigger != null) || !(cgRoot != null))
				{
					return null;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804CDFA0");
				ArinStandingLook arinStandingLook3 = default;
				Dictionary<string, GameObject> dictionary = (CS_0024_003C_003E8__locals88.members = new Dictionary<string, GameObject>((IEqualityComparer<string>)arinStandingLook3));
				bool flag2 = (object)cgRoot == null;
				obj = 0;
				transform = (Transform)0;
				obj2 = (UnityEngine.Object)(object)dictionary;
				arinStandingLook = arinStandingLook3;
				if (!flag2)
				{
					IEnumerator enumerator = cgRoot.GetEnumerator();
					Transform transform2 = default;
					object obj3 = default;
					ArinStandingLook arinStandingLook5 = default;
					while (true)
					{
						if ((object)transform2 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							if (obj3 == null)
							{
								break;
							}
							bool flag3 = (object)transform2 == null;
							ArinStandingLook arinStandingLook4 = null;
							if (!flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
								nint num = (nint)typeof(Transform);
								bool flag4 = (object)arinStandingLook5 == null;
								obj = (object)(&transform2);
								transform = transform2;
								num2 = (nint)typeof(Transform);
								arinStandingLook = arinStandingLook5;
								if (flag4)
								{
									throw new NullReferenceException();
								}
								transform = (Transform)(object)arinStandingLook5;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v181 @ rdx_v66 (Il2CppClass<UnityEngine.Transform>)+130]");
								object obj4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v285 @ r8_v7 (UnityEngine.Transform)+130]");
								nint num3 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v181 @ rdx_v66 (Il2CppClass<UnityEngine.Transform>)+130]");
								bool flag5 = num3 < 0;
								obj = (object)(&transform2);
								num2 = (nint)typeof(Transform);
								arinStandingLook = arinStandingLook5;
								if (!flag5)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v285 @ r8_v7 (UnityEngine.Transform)+C8]");
									object obj5 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v289 @ rax_v115+FFFFFFF8+v288 @ rax_v114*8]");
									bool flag6 = 0 != (nint)typeof(Transform);
									obj = (object)(&transform2);
									num2 = (nint)typeof(Transform);
									arinStandingLook = arinStandingLook5;
									if (!flag6)
									{
										string name = arinStandingLook5.name;
										GameObject gameObject = arinStandingLook5.gameObject;
										bool flag7 = CS_0024_003C_003E8__locals88.members == null;
										obj = (object)(&transform2);
										num2 = unchecked((nint)null);
										arinStandingLook = arinStandingLook5;
										if (!flag7)
										{
											((Dictionary<object, object>)(object)CS_0024_003C_003E8__locals88.members)[(object)name] = gameObject;
											arinStandingLook2 = (ArinStandingLook)0;
											continue;
										}
										throw new NullReferenceException();
									}
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					object obj6 = (object)(&transform2);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
					object obj7 = (object)(&transform2);
					object obj8 = default;
					obj7 = obj8;
					if (obj8 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					}
					ArinStandingLook arinStandingLook6 = default;
					if (arinStandingLook6 != null)
					{
						bool flag8 = CS_0024_003C_003E8__locals88.members == null;
						obj = (object)(&transform2);
						transform = null;
						obj2 = null;
						arinStandingLook = arinStandingLook6;
						if (flag8)
						{
							goto IL_072f;
						}
						((Dictionary<object, object>)(object)CS_0024_003C_003E8__locals88.members)[(object)"ArinSD"] = arinStandingLook6;
						arinStandingLook2 = (ArinStandingLook)0;
					}
					arinStandingLook = (ArinStandingLook)(object)StringComparer.OrdinalIgnoreCase;
					HashSet<string> shown = (HashSet<string>)(object)new HashSet<object>((IEqualityComparer<object>)(object)StringComparer.OrdinalIgnoreCase);
					CS_0024_003C_003E8__locals88.shown = shown;
					obj2 = (UnityEngine.Object)(object)CS_0024_003C_003E8__locals88.members;
					bool flag9 = CS_0024_003C_003E8__locals88.members == null;
					obj = (object)(&transform2);
					transform = (Transform)0;
					if (!flag9)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
						Dictionary<object, object>.Enumerator enumerator2 = default;
						GameObject gameObject2 = default;
						Action<int> result = default;
						while (true)
						{
							if (enumerator2.MoveNext())
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
								if ((object)gameObject2 != null)
								{
									if (gameObject2.activeSelf)
									{
										if (CS_0024_003C_003E8__locals88.shown == null)
										{
											break;
										}
										bool flag10 = CS_0024_003C_003E8__locals88.shown.Add((string)(object)gameObject2);
									}
									continue;
								}
								throw new NullReferenceException();
							}
							((Dictionary<string, GameObject>.Enumerator*)(&enumerator2))->Dispose();
							StageSound stage = new StageSound(CS_0024_003C_003E8__locals88.trigger);
							CS_0024_003C_003E8__locals88.stage = stage;
							Transform parent = cgRoot.parent;
							if ((object)parent == null)
							{
								CS_0024_003C_003E8__locals88.shakeTarget = (RectTransform)parent;
							}
							else
							{
								bool flag11 = (object)parent.GetType() != typeof(RectTransform);
								Transform shakeTarget = null;
								if (!flag11)
								{
									shakeTarget = parent;
								}
								CS_0024_003C_003E8__locals88.shakeTarget = (RectTransform)shakeTarget;
								if ((object)parent.GetType() == typeof(RectTransform))
								{
									return result;
								}
							}
							Action<Row, string> apply = (Row row, string when) =>
							{
								//IL_004e: Expected VT, but got Ref
								//IL_0065: Expected Obj, but got F4
								//IL_00b0: Expected Obj, but got F4
								//IL_00fc: Expected Obj, but got F4
								//IL_03b7: Expected Obj, but got F4
								//IL_0365: Expected Obj, but got F4
								//IL_0268: Expected Obj, but got F4
								//IL_0a86: Expected Obj, but got Ref
								//IL_0a47: Unknown result type (might be due to invalid IL or missing references)
								//IL_0a4c: Expected Obj, but got Unknown
								//IL_0aa1: Expected Obj, but got F4
								//IL_0ad3: Expected Obj, but got F4
								//IL_0b14: Expected Obj, but got F4
								//IL_0a0d: Unknown result type (might be due to invalid IL or missing references)
								//IL_0a12: Expected Obj, but got Unknown
								//IL_0b8f: Expected Obj, but got F4
								//IL_10a9: Expected Obj, but got F4
								//IL_0d60: Expected Obj, but got I4
								//IL_0d95: Expected Obj, but got I4
								//IL_12b1: Expected Obj, but got F4
								//IL_0e02: Unknown result type (might be due to invalid IL or missing references)
								//IL_0e07: Expected Obj, but got Unknown
								//IL_0dd5: Expected Obj, but got F4
								//IL_0e78: Expected Obj, but got F4
								//IL_0d44: Expected Obj, but got F4
								//IL_0d4a: Unknown result type (might be due to invalid IL or missing references)
								//IL_0d4f: Expected Obj, but got Unknown
								//IL_0e3f: Expected Obj, but got F4
								//IL_0cc9: Expected Obj, but got F4
								//IL_0d05: Unknown result type (might be due to invalid IL or missing references)
								//IL_0d0a: Expected Obj, but got Unknown
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
								Dictionary<object, object>.Enumerator enumerator3 = default;
								Dictionary<object, object> dictionary2 = default;
								string line = default;
								Dictionary<object, object>.Enumerator enumerator4 = default;
								float num4 = default;
								while (true)
								{
									if (!enumerator3.MoveNext())
									{
										((Dictionary<string, string>.Enumerator*)(&enumerator3))->Dispose();
										bool flag12 = dictionary2.TryGetValue("Arin_Wear", out var value);
										bool flag13 = !flag12;
										object spec = "";
										if (!flag13)
										{
											spec = value;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v167 @ rbx_v16 (System.Object)+10]");
										bool flag14 = (nint)0 <= (nint)0;
										Dictionary<object, object> dictionary3 = dictionary2;
										if (!flag14)
										{
											if (CS_0024_003C_003E8__locals88.arinLook != null)
											{
												IEnumerator routine = ApplyWear(CS_0024_003C_003E8__locals88.arinLook, (string)spec, when);
												Coroutine coroutine = CS_0024_003C_003E8__locals88.trigger.StartCoroutine(routine);
											}
											dictionary3 = dictionary2;
										}
										bool flag15 = dictionary3.TryGetValue("Layers", out value);
										bool flag16 = !flag15;
										object spec2 = "";
										if (!flag16)
										{
											spec2 = value;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rbx_v19 (System.Object)+10]");
										if ((nint)0 > (nint)0)
										{
											ApplyLayers(CS_0024_003C_003E8__locals88.members, (string)spec2, when);
											dictionary3 = dictionary2;
										}
										bool flag17 = dictionary3.TryGetValue("Pic", out value);
										bool flag18 = !flag17;
										object spec3 = "";
										if (!flag18)
										{
											spec3 = value;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v168 @ rbx_v22 (System.Object)+10]");
										if ((nint)0 > (nint)0)
										{
											LobbyCuts lobbyCuts = LobbyCuts.Get(CS_0024_003C_003E8__locals88.shakeTarget);
											if (lobbyCuts != null)
											{
												lobbyCuts.Run((string)spec3);
											}
											dictionary3 = dictionary2;
										}
										bool flag19 = dictionary3.TryGetValue("Comic", out value);
										bool flag20 = !flag19;
										object spec4 = "";
										if (!flag20)
										{
											spec4 = value;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rbx_v25 (System.Object)+10]");
										if ((nint)0 > (nint)0)
										{
											ApplyComic(CS_0024_003C_003E8__locals88.shakeTarget, (string)spec4, when);
											dictionary3 = dictionary2;
										}
										bool flag21 = dictionary3.TryGetValue("Cut", out value);
										bool flag22 = !flag21;
										string text = "";
										if (!flag22)
										{
											text = (string)value;
										}
										if (text.Length > 0 && int.TryParse(text, out var result2))
										{
											DialogueManager.CutCharsLeft = result2;
										}
										bool flag23 = dictionary3.TryGetValue("Hold", out value);
										bool flag24 = !flag23;
										object s = "";
										if (!flag24)
										{
											s = value;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v177 @ rbx_v29 (System.Object)+10]");
										if ((nint)0 > (nint)0)
										{
											CultureInfo invariantCulture = CultureInfo.InvariantCulture;
											if (float.TryParse((string)s, NumberStyles.Float, invariantCulture, out var result3))
											{
												DialogueManager.HoldSeconds = result3;
											}
										}
										bool flag25 = dictionary3.TryGetValue("Effect", out value);
										bool flag26 = !flag25;
										object spec5 = "";
										if (!flag26)
										{
											spec5 = value;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v178 @ rbx_v32 (System.Object)+10]");
										if ((nint)0 > (nint)0)
										{
											ApplyEffect(CS_0024_003C_003E8__locals88.trigger, CS_0024_003C_003E8__locals88.shakeTarget, CS_0024_003C_003E8__locals88.members, (string)spec5, line);
											dictionary3 = dictionary2;
										}
										bool flag27 = dictionary3.TryGetValue("Loop", out value);
										bool flag28 = !flag27;
										string text2 = "";
										if (!flag28)
										{
											text2 = (string)value;
										}
										if (text2.Length > 0)
										{
											CS_0024_003C_003E8__locals88.stage.Loop(text2, when);
										}
										bool flag29 = dictionary3.TryGetValue("SE", out value);
										bool flag30 = !flag29;
										string text3 = "";
										if (!flag30)
										{
											text3 = (string)value;
										}
										if (text3.Length > 0)
										{
											CS_0024_003C_003E8__locals88.stage.OneShot(text3, when);
										}
										bool flag31 = dictionary3.TryGetValue("Cast", out var value2);
										bool flag32 = !flag31;
										object obj9 = "";
										if (!flag32)
										{
											obj9 = value2;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v548 @ rdi_v22 (System.Object)+10]");
										if ((nint)0 == 0)
										{
											return;
										}
										bool flag33 = ((string)obj9).StartsWith("!");
										bool flag34 = ((string)obj9).StartsWith(">");
										HashSet<string> hashSet = (HashSet<string>)(object)new HashSet<object>((IEqualityComparer<object>)(object)StringComparer.OrdinalIgnoreCase);
										string text4 = ((string)obj9).TrimStart(new char[2] { '!', '>' });
										string[] array = text4.Split(new char[4] { ' ', ',', '+', '/' }, StringSplitOptions.RemoveEmptyEntries);
										StandingFace standingFace = null;
										HashSet<string> hashSet2 = hashSet;
										StandingFace standingFace2 = null;
										while ((nint)standingFace2 < array.Length)
										{
											string text5 = array[(object)standingFace].TrimStart('!');
											if (!text5.Equals("none", StringComparison.OrdinalIgnoreCase) && text5 != "-")
											{
												if (!CS_0024_003C_003E8__locals88.members.ContainsKey(text5))
												{
													string message = "[OpeningStage] Unknown cast name \"" + text5 + "\" (" + when + ")";
													Debug.LogWarning(message);
													standingFace = (StandingFace)(standingFace + 1);
													hashSet2 = hashSet;
													standingFace2 = standingFace;
													continue;
												}
												bool flag35 = hashSet2.Add(text5);
											}
											standingFace = (StandingFace)(standingFace + 1);
											standingFace2 = standingFace;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
										StandingFace standingFace3 = null;
										while (true)
										{
											if (!enumerator4.MoveNext())
											{
												((Dictionary<string, GameObject>.Enumerator*)(&enumerator4))->Dispose();
												return;
											}
											bool flag36 = hashSet == null;
											GameObject gameObject3 = (GameObject)(&enumerator4);
											if (flag36)
											{
												throw new NullReferenceException();
											}
											bool flag37 = ((HashSet<object>)(object)hashSet).Contains((object)num4);
											if (CS_0024_003C_003E8__locals88.shown == null)
											{
												throw new NullReferenceException();
											}
											bool flag38 = ((HashSet<object>)(object)CS_0024_003C_003E8__locals88.shown).Contains((object)num4);
											if (flag37 == flag38)
											{
												continue;
											}
											string text6 = ((Row)(object)dictionary2).Get("Effect");
											string value3 = (string)num4 + ":";
											if (text6 == null)
											{
												throw new NullReferenceException();
											}
											int num5 = text6.IndexOf(value3, StringComparison.OrdinalIgnoreCase);
											int sway = num5 >> 31;
											Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
											if (num4 == 0f)
											{
												throw new NullReferenceException();
											}
											Transform transform3 = ((GameObject)num4).transform;
											bool flag39 = (object)transform3 == null;
											UnityEngine.Object obj10 = standingFace3;
											if (!flag39)
											{
												bool flag40 = (object)transform3.GetType() != typeof(RectTransform);
												obj10 = standingFace3;
												if (!flag40)
												{
													obj10 = transform3;
												}
											}
											string text7 = ((Row)(object)dictionary2).Get("Effect");
											string value4 = (string)num4 + ":shake";
											if (text7 == null)
											{
												throw new NullReferenceException();
											}
											int num6 = text7.IndexOf(value4, StringComparison.OrdinalIgnoreCase);
											int num7 = num6 >> 31;
											int num8 = num7 ^ 1;
											bool flag41 = !flag34;
											object obj11;
											if (!flag41)
											{
												flag41 = !flag37;
												if (!flag37)
												{
													if (obj10 != null && ViaFocus((RectTransform)obj10))
													{
														IEnumerator routine2 = Whoosh((GameObject)num4, 0.3f);
														if ((object)CS_0024_003C_003E8__locals88.trigger == null)
														{
															break;
														}
														Coroutine coroutine2 = CS_0024_003C_003E8__locals88.trigger.StartCoroutine(routine2);
														obj11 = CS_0024_003C_003E8__locals88 + 56;
													}
													else
													{
														if ((object)CS_0024_003C_003E8__locals88.trigger == null)
														{
															throw new NullReferenceException();
														}
														CS_0024_003C_003E8__locals88.trigger.FadeCharacter((GameObject)num4, fadeIn: false);
														obj11 = CS_0024_003C_003E8__locals88 + 56;
													}
													goto IL_0e15;
												}
											}
											object obj12 = !flag41;
											if (obj12 == null)
											{
												int num9 = (flag37 ? 1 : 0) & num8;
												bool flag42 = num9 == 0;
												object obj13 = !flag42;
												if (obj13 == null)
												{
													if ((object)CS_0024_003C_003E8__locals88.trigger == null)
													{
														throw new NullReferenceException();
													}
													CS_0024_003C_003E8__locals88.trigger.FadeCharacter((GameObject)num4, flag37);
													standingFace3 = null;
													goto IL_0dfc;
												}
											}
											if (!flag33)
											{
												sway = 0;
											}
											Switch(CS_0024_003C_003E8__locals88.trigger, (GameObject)num4, flag37, (byte)sway != 0);
											standingFace3 = null;
											goto IL_0dfc;
											IL_0dfc:
											obj11 = CS_0024_003C_003E8__locals88 + 56;
											if (flag37)
											{
												if (obj11 == null)
												{
													throw new NullReferenceException();
												}
												bool flag43 = ((HashSet<string>)obj11).Add((string)num4);
												continue;
											}
											goto IL_0e15;
											IL_0e15:
											if (obj11 == null)
											{
												throw new NullReferenceException();
											}
											bool flag44 = ((HashSet<object>)obj11).Remove((object)num4);
											standingFace3 = null;
										}
										throw new NullReferenceException();
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
									bool flag45 = num4 == 0f;
									Dictionary<object, object>.Enumerator enumerator5 = (Dictionary<object, object>.Enumerator)(&enumerator3);
									if (flag45)
									{
										throw new NullReferenceException();
									}
									if (((string)num4).Length != 0)
									{
										if (num4 == 0f)
										{
											throw new NullReferenceException();
										}
										if (((string)num4).StartsWith("Face_", StringComparison.OrdinalIgnoreCase))
										{
											if (num4 == 0f)
											{
												throw new NullReferenceException();
											}
											string text8 = ((string)num4).Substring(5);
											if (text8 == null)
											{
												throw new NullReferenceException();
											}
											if (!text8.Equals("Arin", StringComparison.OrdinalIgnoreCase))
											{
												if (CS_0024_003C_003E8__locals88.members == null)
												{
													throw new NullReferenceException();
												}
												StandingFace standingFace4;
												if (((Dictionary<object, object>)(object)CS_0024_003C_003E8__locals88.members).TryGetValue((object)text8, out object value5))
												{
													StandingFace component = ((GameObject)value5).GetComponent<StandingFace>();
													standingFace4 = component;
												}
												else
												{
													standingFace4 = null;
												}
												if (standingFace4 == null)
												{
													string[] array2 = new string[5];
													if (array2 == null)
													{
														throw new NullReferenceException();
													}
													if (array2.Length <= 0)
													{
														break;
													}
													array2[0] = "[OpeningStage] No StandingFace for column ";
													if (array2.Length <= 1)
													{
														throw new IndexOutOfRangeException();
													}
													array2[1] = (string)num4;
													if (array2.Length <= 2)
													{
														throw new IndexOutOfRangeException();
													}
													array2[2] = " (";
													if (array2.Length <= 3)
													{
														throw new IndexOutOfRangeException();
													}
													array2[3] = when;
													if (array2.Length <= 4)
													{
														throw new IndexOutOfRangeException();
													}
													array2[4] = ")";
													string message2 = string.Concat(array2);
													Debug.LogWarning(message2);
												}
												else
												{
													if ((object)standingFace4 == null)
													{
														throw new NullReferenceException();
													}
													Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
													standingFace4.SetFace((string)num4);
												}
											}
											else if (CS_0024_003C_003E8__locals88.arinLook != null)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
												ArinFaceScript.Apply(CS_0024_003C_003E8__locals88.arinLook, (string)num4);
											}
										}
									}
								}
								throw new IndexOutOfRangeException();
							};
							CS_0024_003C_003E8__locals88.apply = apply;
							List<KeyValuePair<Coroutine, Action>> pending = new List<KeyValuePair<Coroutine, Action>>();
							CS_0024_003C_003E8__locals88.pending = pending;
							Action<Row, string, float> runAfter = (Action<object, object, float>)((Row row, string when, float wait) =>
							{
								//IL_00ec: Expected Obj, but got I
								//IL_0146: Expected Obj, but got I
								//IL_0166: Expected Obj, but got I
								//IL_012a: Expected VT, but got Ref
								_003C_003Ec__DisplayClass1_0 obj9 = CS_0024_003C_003E8__locals88;
								if (0f < wait)
								{
									bool done = false;
									Action action = () =>
									{
										if (!done)
										{
											_003C_003Ec__DisplayClass1_0 obj15 = obj9;
											done = true;
											Action<Row, string> action3 = obj15.apply;
											string text = when;
											Row row2 = row;
											IntPtr method_code = ((Delegate)action3).method_code;
											IntPtr invoke_impl = ((Delegate)action3).invoke_impl;
											IntPtr method = ((Delegate)action3).method;
											Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v56 @ rax_v2 (System.IntPtr) (should have been resolved before IL gen)");
										}
									};
									IEnumerator routine = Later(wait, action);
									Coroutine key = CS_0024_003C_003E8__locals88.trigger.StartCoroutine(routine);
									KeyValuePair<Coroutine, Action> keyValuePair = new KeyValuePair<Coroutine, Action>(key, action);
									List<KeyValuePair<Coroutine, Action>> list = CS_0024_003C_003E8__locals88.pending;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+1C]");
									_ = (nint)0 + (nint)1;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+10]");
									object obj10 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
									nint num4 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v85 @ rdx_v13+18]");
									if (num4 >= 0)
									{
										object obj11 = default;
										list.AddWithResize((KeyValuePair<Coroutine, Action>)(&obj11));
									}
									else
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
										object obj12 = (nint)0 + (nint)1;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ rcx_v17 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
										object obj13 = (nint)0 + (nint)2;
										object obj14 = obj13 + obj13;
									}
								}
								else
								{
									Action<Row, string> action2 = CS_0024_003C_003E8__locals88.apply;
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v95.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
							});
							CS_0024_003C_003E8__locals88.runAfter = runAfter;
							Action<Row, string> run = (Row row, string when) =>
							{
								//IL_003c: Expected F4, but got I4
								string text = row.Get("Wait");
								bool flag12 = text.Length <= 0;
								float result2 = 0f;
								if (!flag12)
								{
									CultureInfo invariantCulture = CultureInfo.InvariantCulture;
									bool flag13 = float.TryParse(text, NumberStyles.Float, invariantCulture, out result2);
								}
								Action<Row, string, float> action = CS_0024_003C_003E8__locals88.runAfter;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v68 @ rcx_v5 (System.Action`3<WRMY.Lobby.OpeningStageScript+Row, System.String, System.Single>)+18] (should have been resolved before IL gen)");
							};
							CS_0024_003C_003E8__locals88.run = run;
							Action cancelPending = () =>
							{
								//IL_0068: Expected Obj, but got I
								//IL_00b5: Expected I, but got Obj
								//IL_00f4: Expected I, but got Obj
								//IL_0116: Expected I, but got Obj
								List<KeyValuePair<Coroutine, Action>> list = (List<KeyValuePair<Coroutine, Action>>)(object)new List<KeyValuePair<object, object>>((IEnumerable<KeyValuePair<object, object>>)CS_0024_003C_003E8__locals88.pending);
								List<KeyValuePair<Coroutine, Action>> list2 = CS_0024_003C_003E8__locals88.pending;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ r10_v1 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+1C]");
								_ = (nint)0 + (nint)1;
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ r10_v1 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
								if ((nint)0 > (nint)0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ r10_v1 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+10]");
									nint num4 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ r10_v1 (System.Collections.Generic.List`1<System.Collections.Generic.KeyValuePair`2<UnityEngine.Coroutine, System.Action>>)+18]");
									Array.Clear((Array)num4, 0, 0);
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
								nint num5 = 0;
								List<KeyValuePair<Coroutine, Action>>.Enumerator enumerator3 = default;
								Coroutine coroutine = default;
								while (true)
								{
									if (!enumerator3.MoveNext())
									{
										enumerator3.Dispose();
										return;
									}
									bool flag12 = coroutine == null;
									Coroutine coroutine2 = coroutine;
									if (!flag12)
									{
										nint num6 = (nint)typeof(UnityEngine.Object);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v263 @ rcx_v14 (Il2CppClass<UnityEngine.Object>)+E4]");
										bool flag13 = (nint)0 != 0;
										bool flag14 = CS_0024_003C_003E8__locals88.trigger != null;
										bool flag15 = !flag14;
										num5 = unchecked((nint)null);
										if (!flag15)
										{
											CS_0024_003C_003E8__locals88.trigger.StopCoroutine(coroutine);
											num5 = unchecked((nint)null);
										}
										coroutine2 = coroutine;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
									if (coroutine2 == null)
									{
										break;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v213.m_CancellationTokenSource (System.Threading.CancellationTokenSource) (should have been resolved before IL gen)");
								}
								throw new NullReferenceException();
							};
							CS_0024_003C_003E8__locals88.cancelPending = cancelPending;
							Action<string> runTimed = (string moment) =>
							{
								string text = moment + "@";
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
								Dictionary<object, object>.Enumerator enumerator3 = default;
								string text2 = default;
								while (true)
								{
									if (!enumerator3.MoveNext())
									{
										((Dictionary<string, Row>.Enumerator*)(&enumerator3))->Dispose();
										return;
									}
									if (text2 == null)
									{
										throw new NullReferenceException();
									}
									if (text2.StartsWith(text))
									{
										if (text == null)
										{
											throw new NullReferenceException();
										}
										if (text2 == null)
										{
											break;
										}
										string s = text2.Substring(text.Length);
										CultureInfo invariantCulture = CultureInfo.InvariantCulture;
										bool flag12 = float.TryParse(s, NumberStyles.Float, invariantCulture, out var _);
										string text3 = (string)(object)CS_0024_003C_003E8__locals88.runAfter;
										Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
										Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v347 @ rcx_v16 (System.String)+18] (should have been resolved before IL gen)");
									}
								}
								throw new NullReferenceException();
							};
							CS_0024_003C_003E8__locals88.runTimed = runTimed;
							Action<int, int> onMark = (int line, int n) =>
							{
								int num4 = default;
								string text = num4.ToString();
								int num5 = default;
								string text2 = num5.ToString();
								string key = text + "#" + text2;
								bool flag12 = ((Dictionary<object, object>)(object)CS_0024_003C_003E8__locals88.rows).TryGetValue((object)key, out object _);
								bool flag13 = !flag12;
								nint num6 = 0;
								if (!flag13)
								{
									Action<Row, string> action = CS_0024_003C_003E8__locals88.run;
									num6 = ((Delegate)action).method;
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v73.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
								Action<string> action2 = CS_0024_003C_003E8__locals88.runTimed;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v74.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							};
							CS_0024_003C_003E8__locals88.onMark = onMark;
							Action<int> onTyped = (int line) =>
							{
								StopBoxShake();
								int num4 = default;
								string text = num4.ToString();
								string key = text + "end";
								if (((Dictionary<object, object>)(object)CS_0024_003C_003E8__locals88.rows).TryGetValue((object)key, out object _))
								{
									Action<Row, string> action = CS_0024_003C_003E8__locals88.run;
									string text2 = num4.ToString();
									string text3 = text2 + "end";
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v87.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
							};
							CS_0024_003C_003E8__locals88.onTyped = onTyped;
							CS_0024_003C_003E8__locals88.onSpeaker = null;
							Action<string> onSpeaker = (string speaker) =>
							{
								if (speaker == null)
								{
									DialogueManager.PauseMarkReached -= CS_0024_003C_003E8__locals88.onMark;
									DialogueManager.LineTyped -= CS_0024_003C_003E8__locals88.onTyped;
									DialogueManager.SpeakerChanged -= CS_0024_003C_003E8__locals88.onSpeaker;
									StopBoxShake();
									Transform transform4;
									if (CS_0024_003C_003E8__locals88.shakeTarget != null)
									{
										Transform transform3 = CS_0024_003C_003E8__locals88.shakeTarget.Find("Cuts");
										transform4 = transform3;
									}
									else
									{
										transform4 = null;
									}
									if (transform4 != null)
									{
										LobbyCuts component = transform4.GetComponent<LobbyCuts>();
										component.HideAll();
									}
									HideComics(CS_0024_003C_003E8__locals88.shakeTarget);
									ClearDark();
								}
							};
							CS_0024_003C_003E8__locals88.onSpeaker = onSpeaker;
							DialogueManager.PauseMarkReached += CS_0024_003C_003E8__locals88.onMark;
							DialogueManager.LineTyped += CS_0024_003C_003E8__locals88.onTyped;
							DialogueManager.SpeakerChanged += CS_0024_003C_003E8__locals88.onSpeaker;
							return (int line) =>
							{
								StopBoxShake();
								Action action = CS_0024_003C_003E8__locals88.cancelPending;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v55.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								bool flag12 = CS_0024_003C_003E8__locals88.shakeTarget != null;
								bool flag13 = !flag12;
								UnityEngine.Object obj9 = null;
								if (!flag13)
								{
									Transform transform3 = CS_0024_003C_003E8__locals88.shakeTarget.Find("Cuts");
									obj9 = transform3;
								}
								if (obj9 != null)
								{
									LobbyCuts component = ((Component)obj9).GetComponent<LobbyCuts>();
									component.FinishSequence();
								}
								int num4 = default;
								string key = num4.ToString();
								if (((Dictionary<object, object>)(object)CS_0024_003C_003E8__locals88.rows).TryGetValue((object)key, out object _))
								{
									Action<Row, string> action2 = CS_0024_003C_003E8__locals88.run;
									string text = num4.ToString();
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v96.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
								Action<string> action3 = CS_0024_003C_003E8__locals88.runTimed;
								string text2 = num4.ToString();
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v131.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							};
						}
						throw new NullReferenceException();
					}
				}
			}
			goto IL_072f;
			IL_072f:
			num2 = (nint)obj2;
			throw new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CLater_003Ed__2))]
		private static IEnumerator Later(float seconds, Action action)
		{
			_003CLater_003Ed__2 obj = new _003CLater_003Ed__2(0);
			if (obj != null)
			{
				obj.seconds = seconds;
				obj.action = action;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static void Switch(MonoBehaviour host, GameObject go, bool on, bool sway)
		{
			//IL_006b: Expected Obj, but got I4
			CanvasGroup component = go.GetComponent<CanvasGroup>();
			if (component != null)
			{
				component.alpha = 1f;
			}
			go.SetActive(on);
			object obj = sway & on;
			if (obj == null)
			{
				return;
			}
			Transform transform = go.transform;
			bool flag = (object)transform == null;
			RectTransform rt = null;
			if (!flag)
			{
				bool flag2 = (object)transform.GetType() != typeof(RectTransform);
				rt = null;
				if (!flag2)
				{
					rt = (RectTransform)transform;
				}
			}
			IEnumerator routine = Sway(rt, 14f, 0.2f);
			Coroutine coroutine = host.StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CWhoosh_003Ed__4))]
		private static IEnumerator Whoosh(GameObject go, float seconds)
		{
			_003CWhoosh_003Ed__4 obj = new _003CWhoosh_003Ed__4(0);
			if (obj != null)
			{
				obj.go = go;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static void Nudge(RectTransform rt, Vector2 basePos, Vector2 offset, bool viaFocus)
		{
			if (!viaFocus)
			{
				Vector2 anchoredPosition = default;
				rt.anchoredPosition = anchoredPosition;
			}
			else
			{
				SpeakerFocus.SetNudge(rt, offset);
			}
		}

		private static bool ViaFocus(RectTransform rt)
		{
			//IL_0095: Expected I4, but got Obj
			if ((object)rt != null)
			{
				Transform parent = rt.parent;
				bool flag = parent != null;
				if (!flag)
				{
					return flag;
				}
				Transform parent2 = rt.parent;
				if ((object)parent2 != null)
				{
					SpeakerFocus component = parent2.GetComponent<SpeakerFocus>();
					return component != null;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		[IteratorStateMachine(typeof(_003CSway_003Ed__7))]
		private static IEnumerator Sway(RectTransform rt, float px, float seconds)
		{
			_003CSway_003Ed__7 obj = new _003CSway_003Ed__7(0);
			if (obj != null)
			{
				obj.rt = rt;
				obj.px = px;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CZoom_003Ed__8))]
		private static IEnumerator Zoom(RectTransform rt, float to, float seconds)
		{
			_003CZoom_003Ed__8 obj = new _003CZoom_003Ed__8(0);
			if (obj != null)
			{
				obj.rt = rt;
				obj.to = to;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CJolt_003Ed__9))]
		private static IEnumerator Jolt(RectTransform rt, float px, float seconds)
		{
			_003CJolt_003Ed__9 obj = new _003CJolt_003Ed__9(0);
			if (obj != null)
			{
				obj.rt = rt;
				obj.px = px;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static void ApplyLayers(Dictionary<string, GameObject> members, string spec, string line)
		{
			//IL_0062: Expected Obj, but got I4
			//IL_006b: Expected Obj, but got I4
			//IL_0075: Expected Obj, but got I4
			//IL_011b: Expected I4, but got Obj
			//IL_034d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0352: Expected Obj, but got Unknown
			//IL_02b2: Unknown result type (might be due to invalid IL or missing references)
			//IL_02b7: Expected Obj, but got Unknown
			//IL_02c0: Expected Obj, but got I4
			//IL_02f6: Unknown result type (might be due to invalid IL or missing references)
			//IL_02fb: Expected Obj, but got Unknown
			//IL_0304: Expected Obj, but got I4
			string[] array = spec.Split(new char[2] { ' ', ',' }, StringSplitOptions.RemoveEmptyEntries);
			object value = null;
			object obj = 47;
			object obj2 = 0;
			object obj3 = 0;
			while ((nint)obj3 < array.Length)
			{
				bool flag = array[obj2].StartsWith("-");
				bool active = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
				char[] trimChars = new char[2] { '+', '-' };
				string text = array[obj2].TrimStart(trimChars);
				string[] array2 = text.Split(new char[1] { (char)(int)obj }, 2);
				if (array2.Length >= 2 && ((Dictionary<object, object>)(object)members).TryGetValue((object)array2[0], out value))
				{
					Transform transform = ((GameObject)value).transform;
					Transform transform2 = FindDeep(transform, array2[1]);
					if (transform2 == null)
					{
						string message = "[OpeningStage] " + array2[0] + " has no \"" + array2[1] + "\" (line " + line + ")";
						Debug.LogWarning(message);
						obj2++;
						obj = 47;
						obj3 = obj2;
					}
					else
					{
						GameObject gameObject = transform2.gameObject;
						gameObject.SetActive(active);
						obj2++;
						obj = 47;
						obj3 = obj2;
					}
				}
				else
				{
					string message2 = "[OpeningStage] Bad Layers item \"" + array[obj2] + "\" on line " + line;
					Debug.LogWarning(message2);
					obj2++;
					obj3 = obj2;
				}
			}
		}

		private unsafe static Transform FindDeep(Transform root, string childName)
		{
			//IL_0226: Expected Obj, but got Ref
			//IL_0242: Expected Obj, but got Ref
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
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v148 @ r8_v1 (Il2CppMethodInfo)+130]");
							nint num4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v74 @ rdx_v12 (Il2CppClass<UnityEngine.Transform>)+130]");
							bool flag3 = num4 < 0;
							obj2 = (object)(&intPtr);
							num3 = (nint)typeof(Transform);
							transform3 = transform2;
							if (!flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v148 @ r8_v1 (Il2CppMethodInfo)+C8]");
								object obj4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v159 @ rax_v25+FFFFFFF8+v158 @ rax_v24*8]");
								bool flag4 = 0 != (nint)typeof(Transform);
								obj2 = (object)(&intPtr);
								num3 = (nint)typeof(Transform);
								transform3 = transform2;
								if (!flag4)
								{
									string name = transform2.name;
									if (name != childName)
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

		[IteratorStateMachine(typeof(_003CApplyWear_003Ed__13))]
		private static IEnumerator ApplyWear(ArinStandingLook look, string spec, string line)
		{
			_003CApplyWear_003Ed__13 obj = new _003CApplyWear_003Ed__13(0);
			if (obj != null)
			{
				obj.look = look;
				obj.spec = spec;
				obj.line = line;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CFadeWear_003Ed__14))]
		private static IEnumerator FadeWear(Image img, Action<bool> set, bool on, Vector2 slide, float seconds)
		{
			_003CFadeWear_003Ed__14 obj = new _003CFadeWear_003Ed__14(0);
			if (obj != null)
			{
				obj.img = img;
				obj.set = set;
				obj.slide = slide;
				obj.on = on;
				float seconds2 = default;
				obj.seconds = seconds2;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static Transform RootOf(RectTransform dialogueLayer)
		{
			if (!(dialogueLayer != null))
			{
				goto IL_00d0;
			}
			if ((object)dialogueLayer != null)
			{
				Canvas componentInParent = dialogueLayer.GetComponentInParent<Canvas>();
				if (!(componentInParent != null))
				{
					goto IL_00d0;
				}
				if ((object)componentInParent != null)
				{
					Canvas rootCanvas = componentInParent.rootCanvas;
					if ((object)rootCanvas != null)
					{
						return rootCanvas.transform;
					}
				}
			}
			return (Transform)(object)new NullReferenceException();
			IL_00d0:
			return null;
		}

		private static void ApplyComic(RectTransform dialogueLayer, string spec, string line)
		{
			//IL_0086: Expected Obj, but got I4
			//IL_0090: Expected Obj, but got I4
			//IL_02a0: Unknown result type (might be due to invalid IL or missing references)
			//IL_02a5: Expected Obj, but got Unknown
			//IL_01d9: Unknown result type (might be due to invalid IL or missing references)
			//IL_01de: Expected Obj, but got Unknown
			//IL_01b4: Unknown result type (might be due to invalid IL or missing references)
			//IL_01b9: Expected Obj, but got Unknown
			Transform transform = RootOf(dialogueLayer);
			if (!(transform != null))
			{
				return;
			}
			string[] array = spec.Split(new char[2] { ' ', ',' }, StringSplitOptions.RemoveEmptyEntries);
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj2 < array.Length)
			{
				bool flag = array[obj].StartsWith("-");
				bool flag2 = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
				char[] trimChars = new char[2] { '+', '-' };
				string text = array[obj].TrimStart(trimChars);
				if (text.Length != 0)
				{
					ComicCutPopup comicCutPopup = FindComic(transform, text, flag2);
					if (!(comicCutPopup == null))
					{
						if (!flag2)
						{
							comicCutPopup.Hide();
							obj++;
							obj2 = obj;
						}
						else
						{
							comicCutPopup.Show();
							obj++;
							obj2 = obj;
						}
						continue;
					}
					if (flag2)
					{
						string message = "[OpeningStage] No comic cut \"" + text + "\" (line " + line + ")";
						Debug.LogWarning(message);
					}
				}
				obj++;
				obj2 = obj;
			}
		}

		private static ComicCutPopup FindComic(Transform root, string name, bool create)
		{
			//IL_0020: Expected Obj, but got I4
			//IL_0029: Expected Obj, but got I4
			//IL_0092: Unknown result type (might be due to invalid IL or missing references)
			//IL_0097: Expected Obj, but got Unknown
			ComicCutPopup[] componentsInChildren = root.GetComponentsInChildren<ComicCutPopup>(includeInactive: true);
			object obj = 0;
			object obj2 = 0;
			GameObject gameObject2;
			while (true)
			{
				if ((nint)obj < componentsInChildren.Length)
				{
					if ((nint)obj2 < componentsInChildren.Length)
					{
						string name2 = componentsInChildren[obj2].name;
						if (name2 != name)
						{
							obj2++;
							obj = obj2;
							continue;
						}
						return componentsInChildren[obj2];
					}
					goto IL_02d4;
				}
				if (create && componentsInChildren.Length != 0)
				{
					string path = "ComicCuts/" + name;
					Sprite sprite = Resources.Load<Sprite>(path);
					if (sprite != null)
					{
						if (componentsInChildren.Length > 0)
						{
							GameObject gameObject = componentsInChildren[0].gameObject;
							Transform transform = componentsInChildren[0].transform;
							Transform parent = transform.parent;
							gameObject2 = UnityEngine.Object.Instantiate(gameObject, parent);
							gameObject2.name = name;
							gameObject2.SetActive(value: false);
							Transform transform2 = gameObject2.transform;
							Transform transform3 = componentsInChildren[0].transform;
							int siblingIndex = transform3.GetSiblingIndex();
							int siblingIndex2 = siblingIndex + 1;
							transform2.SetSiblingIndex(siblingIndex2);
							Image component = gameObject2.GetComponent<Image>();
							if (component != null)
							{
								component.sprite = sprite;
								component.SetNativeSize();
							}
							break;
						}
						goto IL_02d4;
					}
				}
				return null;
				IL_02d4:
				return (ComicCutPopup)(object)new IndexOutOfRangeException();
			}
			CanvasGroup component2 = gameObject2.GetComponent<CanvasGroup>();
			if (component2 != null)
			{
				component2.alpha = 0f;
			}
			return gameObject2.GetComponent<ComicCutPopup>();
		}

		private static void HideComics(RectTransform dialogueLayer)
		{
			//IL_004f: Expected Obj, but got I4
			//IL_0058: Expected Obj, but got I4
			//IL_00ad: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b2: Expected Obj, but got Unknown
			Transform transform = RootOf(dialogueLayer);
			if (!(transform != null))
			{
				return;
			}
			ComicCutPopup[] componentsInChildren = transform.GetComponentsInChildren<ComicCutPopup>(includeInactive: true);
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj < componentsInChildren.Length)
			{
				ComicCutPopup comicCutPopup = componentsInChildren[obj2];
				if (comicCutPopup.IsShown)
				{
					comicCutPopup.Hide();
				}
				obj2++;
				obj = obj2;
			}
		}

		private unsafe static void Dark(MonoBehaviour host, RectTransform dialogueLayer, bool on, float seconds)
		{
			//IL_0951: Expected F4, but got I4
			//IL_08fa: Expected Obj, but got I
			//IL_0926: Expected Obj, but got I
			//IL_06eb: Expected Obj, but got I
			//IL_06eb: Expected Obj, but got I
			//IL_0177: Expected VT, but got Obj
			//IL_087b: Expected I, but got Obj
			//IL_08b9: Expected Obj, but got I
			//IL_023a: Expected VT, but got Obj
			//IL_01d5: Expected I, but got Obj
			//IL_01e5: Expected Obj, but got I
			//IL_05a2: Expected I, but got Obj
			//IL_05d2: Expected Obj, but got I
			//IL_02ee: Expected Obj, but got I4
			//IL_0268: Expected I, but got Obj
			//IL_0278: Expected Obj, but got I
			//IL_0609: Expected F4, but got VT
			//IL_033a: Expected Obj, but got I4
			//IL_0645: Expected F4, but got I4
			//IL_0684: Expected F4, but got I4
			//IL_07e9: Expected Obj, but got I4
			//IL_07f7: Expected I, but got Obj
			//IL_044a: Expected Obj, but got I4
			//IL_0450: Expected Obj, but got I
			//IL_0849: Expected Obj, but got I4
			//IL_04a6: Expected I, but got Obj
			//IL_04b6: Expected Obj, but got I
			//IL_04e2: Expected VT, but got I4
			//IL_04f4: Expected Obj, but got I4
			//IL_04fc: Expected Obj, but got Ref
			//IL_0512: Expected I, but got Obj
			//IL_052f: Expected VT, but got I4
			//IL_0541: Expected Obj, but got I4
			UnityEngine.Object obj;
			Type[] array;
			UnityEngine.Object obj2;
			if (_dark == null)
			{
				if (!on)
				{
					return;
				}
				Transform transform = RootOf(dialogueLayer);
				if (!(transform != null))
				{
					return;
				}
				bool flag = (object)transform == null;
				obj = null;
				array = null;
				obj2 = transform;
				if (!flag)
				{
					Transform transform2 = transform.Find("Black");
					Image image;
					if (transform2 != null)
					{
						bool flag2 = (object)transform2 == null;
						obj = null;
						array = null;
						obj2 = transform2;
						if (flag2)
						{
							goto IL_076c;
						}
						Image component = transform2.GetComponent<Image>();
						image = component;
					}
					else
					{
						image = null;
					}
					Vector2 vector = default;
					if (image == null)
					{
						Type[] array2 = new Type[2];
						Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
						bool flag3 = array2 == null;
						obj = null;
						array = null;
						obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
						if (!flag3)
						{
							if ((object)typeFromHandle != null)
							{
								nint num = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1041 @ rdx_v60 (Il2CppClass<System.Type[]>)+40]");
								obj = (UnityEngine.Object)0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj3 = default;
								bool flag4 = obj3 == null;
								array = null;
								obj2 = (UnityEngine.Object)(object)typeFromHandle;
								if (flag4)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									Type type = default;
									throw type;
								}
							}
							array2[0] = typeFromHandle;
							Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
							if ((object)typeFromHandle2 != null)
							{
								nint num2 = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1083 @ rdx_v58 (Il2CppClass<System.Type[]>)+40]");
								object obj4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj5 = default;
								bool flag5 = obj5 == null;
								array = null;
								Type type2 = typeFromHandle2;
								if (flag5)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj6 = default;
									throw obj6;
								}
							}
							array2[1] = typeFromHandle2;
							GameObject gameObject = new GameObject("StageDark", array2);
							bool flag6 = (object)gameObject == null;
							object obj7 = 0;
							obj = (UnityEngine.Object)(object)"StageDark";
							array = array2;
							obj2 = gameObject;
							if (!flag6)
							{
								Transform transform3 = gameObject.transform;
								bool flag7 = (object)transform3 == null;
								obj7 = 0;
								obj = (UnityEngine.Object)(object)typeof(RectTransform);
								array = array2;
								obj2 = gameObject;
								if (!flag7)
								{
									bool flag8 = (object)transform3.GetType() != typeof(RectTransform);
									Transform transform4 = null;
									if (!flag8)
									{
										transform4 = transform3;
									}
									bool flag9 = (object)transform4 == null;
									obj7 = 0;
									nint num3 = (nint)typeof(RectTransform);
									array = array2;
									if (flag9)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
										throw new IndexOutOfRangeException();
									}
									transform4.SetParent(transform, worldPositionStays: false);
									float screenHeight = default;
									Vector2 mouseClickPosition = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
									((RectTransform)transform4).anchorMin = mouseClickPosition;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDEC0");
									Vector2 anchorMax = default;
									((RectTransform)transform4).anchorMax = anchorMax;
									((RectTransform)transform4).offsetMin = vector;
									((RectTransform)transform4).offsetMax = vector;
									Canvas canvas = gameObject.AddComponent<Canvas>();
									bool flag10 = (object)canvas == null;
									Vector2 vector2 = vector;
									screenHeight = 200f;
									obj7 = 0;
									obj = (UnityEngine.Object)0;
									array = null;
									obj2 = gameObject;
									if (!flag10)
									{
										canvas.overrideSorting = true;
										canvas.sortingOrder = 30;
										Image image2 = (_dark = gameObject.GetComponent<Image>());
										obj2 = _dark;
										bool flag11 = (object)_dark == null;
										vector2 = vector;
										screenHeight = 200f;
										obj7 = 0;
										obj = image2;
										array = null;
										if (!flag11)
										{
											nint num4 = (nint)obj2;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1169 @ r8_v31 (Il2CppClass<UnityEngine.Object>)+2B0]");
											array = (Type[])0;
											Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1169 @ r8_v31 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
											obj2 = _dark;
											bool flag12 = (object)_dark == null;
											vector2 = (Vector2)0;
											screenHeight = 200f;
											obj7 = 0;
											object obj8 = default;
											obj = (UnityEngine.Object)(&obj8);
											if (!flag12)
											{
												nint num5 = (nint)obj2;
												Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1173 @ r8_v33 (Il2CppClass<UnityEngine.Object>)+2C8] (should have been resolved before IL gen)");
												_darkOwned = true;
												vector2 = (Vector2)0;
												screenHeight = 200f;
												obj7 = 0;
												goto IL_08c7;
											}
										}
									}
								}
							}
						}
					}
					else
					{
						_dark = image;
						nint num6 = (nint)typeof(OpeningStageScript);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v612 @ rax_v63 (Il2CppClass<WRMY.Lobby.OpeningStageScript>)+B8]");
						nint num7 = 0;
						_darkOwned = false;
						bool flag13 = (object)transform2 == null;
						obj = image;
						array = null;
						obj2 = (UnityEngine.Object)num7;
						if (!flag13)
						{
							GameObject gameObject2 = transform2.gameObject;
							bool flag14 = (object)gameObject2 == null;
							obj = null;
							array = null;
							obj2 = transform2;
							if (!flag14)
							{
								bool activeSelf = gameObject2.activeSelf;
								nint num8 = (nint)typeof(OpeningStageScript);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v628 @ rcx_v58 (Il2CppClass<WRMY.Lobby.OpeningStageScript>)+B8]");
								nint num9 = 0;
								_blackWasActive = activeSelf;
								bool flag15 = (object)image == null;
								obj = (UnityEngine.Object)num9;
								array = null;
								obj2 = (UnityEngine.Object)(object)typeof(OpeningStageScript);
								if (!flag15)
								{
									Color color = image.color;
									_blackAlpha = (float)vector;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18049CD00");
									GameObject gameObject3 = transform2.gameObject;
									bool flag16 = (object)gameObject3 == null;
									Vector2 vector2 = vector;
									float screenHeight = 0f;
									obj = null;
									array = null;
									obj2 = transform2;
									if (!flag16)
									{
										gameObject3.SetActive(value: true);
										vector2 = vector;
										screenHeight = 0f;
										goto IL_08c7;
									}
								}
							}
						}
					}
				}
				goto IL_076c;
			}
			goto IL_08c7;
			IL_076c:
			throw new NullReferenceException();
			IL_08c7:
			if (_darkAnim != null && _darkHost != null)
			{
				obj = (UnityEngine.Object)(object)typeof(OpeningStageScript);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v785 @ rdx_v6 (UnityEngine.Object)+B8]");
				object obj9 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v617 @ rax_v43+18]");
				bool flag17 = (nint)0 == 0;
				array = null;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v617 @ rax_v43+18]");
				obj2 = (UnityEngine.Object)0;
				if (flag17)
				{
					goto IL_076c;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v617 @ rax_v43+18]");
				nint num10 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v617 @ rax_v43+10]");
				((MonoBehaviour)num10).StopCoroutine((Coroutine)0);
			}
			_darkHost = host;
			bool flag18 = !on;
			float target = 0f;
			if (!flag18)
			{
				target = 1f;
			}
			_003CFadeDark_003Ed__28 obj10 = new _003CFadeDark_003Ed__28(0);
			bool flag19 = obj10 == null;
			obj = null;
			array = null;
			obj2 = (UnityEngine.Object)(object)obj10;
			if (!flag19)
			{
				obj10.target = target;
				obj10.seconds = seconds;
				bool flag20 = (object)host == null;
				obj = null;
				array = null;
				obj2 = (UnityEngine.Object)(object)obj10;
				if (!flag20)
				{
					Coroutine darkAnim = host.StartCoroutine(obj10);
					_darkAnim = darkAnim;
					return;
				}
			}
			goto IL_076c;
		}

		private unsafe static void SetAlpha(Image img, float a)
		{
			//IL_001a: Expected VT, but got Ref
			Color color = img.color;
			object obj = default;
			img.color = (Color)(&obj);
		}

		[IteratorStateMachine(typeof(_003CFadeDark_003Ed__28))]
		private static IEnumerator FadeDark(float target, float seconds)
		{
			_003CFadeDark_003Ed__28 obj = new _003CFadeDark_003Ed__28(0);
			if (obj != null)
			{
				obj.target = target;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe static void ClearDark()
		{
			//IL_0099: Expected VT, but got Ref
			if (_darkAnim != null && _darkHost != null)
			{
				_darkHost.StopCoroutine(_darkAnim);
			}
			_darkAnim = null;
			if (_dark != null)
			{
				if (!_darkOwned)
				{
					Color color = _dark.color;
					object obj = default;
					_dark.color = (Color)(&obj);
					GameObject gameObject = _dark.gameObject;
					gameObject.SetActive(_blackWasActive);
				}
				else
				{
					GameObject gameObject2 = _dark.gameObject;
					UnityEngine.Object.Destroy(gameObject2);
				}
			}
			_dark = null;
		}

		private static void ApplyEffect(MonoBehaviour host, RectTransform dialogueLayer, Dictionary<string, GameObject> members, string spec, string line)
		{
			//IL_0036: Expected Obj, but got I4
			//IL_003f: Expected Obj, but got I4
			//IL_0338: Unknown result type (might be due to invalid IL or missing references)
			//IL_033d: Expected Obj, but got Unknown
			//IL_075d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0762: Expected Obj, but got Unknown
			//IL_0505: Unknown result type (might be due to invalid IL or missing references)
			//IL_050a: Expected Obj, but got Unknown
			//IL_0205: Unknown result type (might be due to invalid IL or missing references)
			//IL_020a: Expected Obj, but got Unknown
			//IL_06ab: Unknown result type (might be due to invalid IL or missing references)
			//IL_06b0: Expected Obj, but got Unknown
			//IL_04df: Unknown result type (might be due to invalid IL or missing references)
			//IL_04e4: Expected Obj, but got Unknown
			string[] array = spec.Split(new char[3] { ' ', ',', '+' }, StringSplitOptions.RemoveEmptyEntries);
			object value = null;
			string text2 = default;
			string text = text2;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj2 < array.Length)
			{
				string[] array2 = array[obj].Split(':');
				if (array2.Length > 1)
				{
					string key = array2[0].Trim();
					if (((Dictionary<object, object>)(object)members).TryGetValue((object)key, out value))
					{
						Transform transform = ((GameObject)value).transform;
						bool flag = (object)transform == null;
						RectTransform rt = null;
						if (!flag)
						{
							bool flag2 = (object)transform.GetType() != typeof(RectTransform);
							rt = null;
							if (!flag2)
							{
								rt = (RectTransform)transform;
							}
						}
						string text3 = array2[1].Trim();
						IEnumerator routine;
						Coroutine coroutine;
						switch (text3.ToLowerInvariant())
						{
						case "shake":
						{
							float px2 = Num(array2, 2, 9f);
							float seconds = Num(array2, 3, 0.8f);
							routine = Jolt(rt, px2, seconds);
							goto IL_01eb;
						}
						case "sway":
						{
							float px = Num(array2, 2, 14f);
							float seconds = Num(array2, 3, 0.2f);
							routine = Sway(rt, px, seconds);
							goto IL_01eb;
						}
						case "zoom":
							{
								float to = Num(array2, 2, 1f);
								float seconds = Num(array2, 3, 0f);
								routine = Zoom(rt, to, seconds);
								goto IL_01eb;
							}
							IL_01eb:
							coroutine = host.StartCoroutine(routine);
							obj++;
							text = text2;
							obj2 = obj;
							continue;
						}
						text = text2;
						goto IL_07b2;
					}
				}
				if (array2.Length > 1)
				{
					string text4 = array2[0].Trim();
					if (text4.Equals("box", StringComparison.OrdinalIgnoreCase))
					{
						string text5 = array2[1].Trim();
						if (!text5.Equals("stop", StringComparison.OrdinalIgnoreCase))
						{
							string text6 = array2[1].Trim();
							if (text6.Equals("shake", StringComparison.OrdinalIgnoreCase) && dialogueLayer != null)
							{
								StopBoxShake();
								_boxHost = host;
								float seconds = Num(array2, 2, 7f);
								IEnumerator routine2 = BoxShake(dialogueLayer, seconds);
								Coroutine boxShake = host.StartCoroutine(routine2);
								_boxShake = boxShake;
								obj++;
								obj2 = obj;
								continue;
							}
							goto IL_07b2;
						}
						StopBoxShake();
						obj++;
						obj2 = obj;
						continue;
					}
				}
				string text7 = array2[0].Trim();
				string text8 = text7.ToLowerInvariant();
				if (text8 != "dark" && text8 != "light")
				{
					if (!(text8 == "shake"))
					{
						goto IL_07b2;
					}
					if (dialogueLayer != null)
					{
						Canvas componentInParent = dialogueLayer.GetComponentInParent<Canvas>();
						if (componentInParent != null)
						{
							float strength = Num(array2, 1, 45f);
							float seconds = Num(array2, 2, 0.9f);
							StopShake();
							_shakeHost = host;
							Canvas rootCanvas = componentInParent.rootCanvas;
							Transform transform2 = rootCanvas.transform;
							IEnumerator routine3 = Shake(transform2, strength, seconds);
							Coroutine shake = host.StartCoroutine(routine3);
							_shake = shake;
							obj++;
							obj2 = obj;
							continue;
						}
					}
				}
				else if (dialogueLayer != null)
				{
					string text9 = array2[0].Trim();
					bool flag3 = text9.Equals("dark", StringComparison.OrdinalIgnoreCase);
					float seconds = Num(array2, 1, 0.6f);
					Dark(host, dialogueLayer, flag3, seconds);
				}
				obj++;
				obj2 = obj;
				continue;
				IL_07b2:
				string message = "[OpeningStage] Unknown Effect \"" + array[obj] + "\" on line " + text;
				Debug.LogWarning(message);
				obj++;
				obj2 = obj;
			}
		}

		[IteratorStateMachine(typeof(_003CBoxShake_003Ed__43))]
		private static IEnumerator BoxShake(RectTransform dialogueLayer, float px)
		{
			_003CBoxShake_003Ed__43 obj = new _003CBoxShake_003Ed__43(0);
			if (obj != null)
			{
				obj.dialogueLayer = dialogueLayer;
				obj.px = px;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private unsafe static void StopBoxShake()
		{
			//IL_012d: Expected VT, but got Ref
			if (_boxShake != null && _boxHost != null)
			{
				_boxHost.StopCoroutine(_boxShake);
			}
			_boxShake = null;
			if (_boxParts == null)
			{
				return;
			}
			int num = 0;
			object obj = default;
			while (true)
			{
				List<RectTransform> boxParts = _boxParts;
				if (num < boxParts._size)
				{
					RectTransform rectTransform = _boxParts[num];
					if (rectTransform != null)
					{
						RectTransform rectTransform2 = _boxParts[num];
						Vector2 anchoredPosition = _boxPos[num];
						rectTransform2.anchoredPosition = anchoredPosition;
						RectTransform rectTransform3 = _boxParts[num];
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
						rectTransform3.localRotation = (Quaternion)(&obj);
					}
					num++;
					continue;
				}
				break;
			}
			_boxParts = null;
		}

		private static float Num(string[] parts, int i, float fallback)
		{
			if (parts.Length > i)
			{
				CultureInfo invariantCulture = CultureInfo.InvariantCulture;
				if (float.TryParse(parts[i], NumberStyles.Float, invariantCulture, out var result))
				{
					return result;
				}
			}
			return fallback;
		}

		private unsafe static void StopShake()
		{
			//IL_00d6: Expected VT, but got Ref
			//IL_00f2: Expected VT, but got Ref
			//IL_010e: Expected VT, but got Ref
			if (_shake != null && _shakeHost != null)
			{
				_shakeHost.StopCoroutine(_shake);
			}
			_shake = null;
			if (_shakeParts == null)
			{
				return;
			}
			int num = 0;
			object obj = default;
			object obj2 = default;
			object obj3 = default;
			object obj4 = default;
			object obj5 = default;
			while (true)
			{
				List<Transform> shakeParts = _shakeParts;
				if (num < shakeParts._size)
				{
					Transform transform = _shakeParts[num];
					if (transform != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181027790");
						transform.localPosition = (Vector3)(&obj);
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181027790");
						transform.localScale = (Vector3)(&obj2);
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
						transform.localRotation = (Quaternion)(&obj3);
						obj2 = obj4;
						obj = obj5;
					}
					num++;
					continue;
				}
				break;
			}
			_shakeParts = null;
		}

		[IteratorStateMachine(typeof(_003CShake_003Ed__47))]
		private static IEnumerator Shake(Transform root, float strength, float seconds)
		{
			_003CShake_003Ed__47 obj = new _003CShake_003Ed__47(0);
			if (obj != null)
			{
				obj.root = root;
				obj.strength = strength;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public static bool ShakesOnEntry(string dialogueFile, string member)
		{
			//IL_010c: Expected I4, but got Obj
			Dictionary<string, Row> dictionary = Load(dialogueFile);
			if (dictionary != null && ((Dictionary<object, object>)(object)dictionary).TryGetValue((object)"0", out object value))
			{
				if (value != null)
				{
					string text = ((Row)value).Get("Effect");
					string value2 = member + ":shake";
					if (text != null)
					{
						int num = text.IndexOf(value2, StringComparison.OrdinalIgnoreCase);
						int num2 = num >> 31;
						return (byte)(num2 ^ 1) != 0;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			return false;
		}

		private static Dictionary<string, Row> Load(string file)
		{
			Dictionary<string, Row> dictionary = LoadStageFile(file);
			if (dictionary == null)
			{
				return LoadColumns(file);
			}
			return dictionary;
		}

		private static Dictionary<string, Row> LoadStageFile(string file)
		{
			//IL_0199: Expected Obj, but got I4
			//IL_0301: Unknown result type (might be due to invalid IL or missing references)
			//IL_0306: Expected Obj, but got Unknown
			string path = "Dialogue/" + file + "_stage";
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			Dictionary<string, Row> dictionary;
			if (textAsset != null)
			{
				string text = textAsset.text;
				string[] array = text.Split('\n');
				if (array.Length != 0)
				{
					if (array.Length <= 0)
					{
						goto IL_036d;
					}
					List<string> list = ParseLine(array[0]);
					int num = 0;
					for (int num2 = 0; num2 < list._size; num2 = num)
					{
						string text2 = list[num];
						string value = text2.TrimStart('\ufeff');
						((List<object>)(object)list)[num] = value;
						num++;
					}
					int num3 = ((List<object>)(object)list).IndexOf((object)"Line");
					if (num3 >= 0)
					{
						dictionary = new Dictionary<string, Row>(StringComparer.OrdinalIgnoreCase);
						for (object obj = 1; (nint)obj < array.Length; obj++)
						{
							if ((nint)obj < array.Length)
							{
								string value2 = array[obj].Trim();
								if (string.IsNullOrEmpty(value2))
								{
									continue;
								}
								if ((nint)obj < array.Length)
								{
									List<string> list2 = ParseLine(array[obj]);
									string text3 = Cell(list2, num3);
									string text4 = text3.Replace(" ", "");
									if (text4.Length != 0)
									{
										char c = text4[0];
										if (char.IsDigit(c))
										{
											Row value3 = MakeRow(list, list2);
											((Dictionary<object, object>)(object)dictionary)[(object)text4] = value3;
										}
									}
									continue;
								}
							}
							goto IL_036d;
						}
						goto IL_03a1;
					}
					string message = "[OpeningStage] " + file + "_stage.csv needs a \"Line\" column";
					Debug.LogWarning(message);
				}
			}
			dictionary = null;
			goto IL_03a1;
			IL_03a1:
			return dictionary;
			IL_036d:
			return (Dictionary<string, Row>)(object)new IndexOutOfRangeException();
		}

		private static Dictionary<string, Row> LoadColumns(string file)
		{
			//IL_0103: Expected Obj, but got I4
			//IL_0202: Unknown result type (might be due to invalid IL or missing references)
			//IL_0207: Expected Obj, but got Unknown
			string path = "Dialogue/" + file;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (!(textAsset != null))
			{
				goto IL_0219;
			}
			Dictionary<string, Row> dictionary;
			if ((object)textAsset != null)
			{
				string text = textAsset.text;
				if (text != null)
				{
					string[] array = text.Split('\n');
					if (array != null)
					{
						if (array.Length == 0)
						{
							goto IL_0219;
						}
						List<string> header = ParseLine(array[0]);
						dictionary = new Dictionary<string, Row>();
						int num = 0;
						int num2 = 0;
						int num3;
						for (object obj = 1; (nint)obj < array.Length; obj++, num = num3)
						{
							if (array[obj] != null)
							{
								string value = array[obj].Trim();
								bool flag = string.IsNullOrEmpty(value);
								num3 = num;
								if (flag)
								{
									continue;
								}
								num3 = num + 1;
								string key = num2.ToString();
								List<string> fields = ParseLine(array[obj]);
								Row value2 = MakeRow(header, fields);
								if (dictionary != null)
								{
									((Dictionary<object, object>)(object)dictionary)[(object)key] = value2;
									num2 = num;
									continue;
								}
							}
							goto IL_0247;
						}
						goto IL_0276;
					}
				}
			}
			goto IL_0247;
			IL_0276:
			return dictionary;
			IL_0219:
			dictionary = null;
			goto IL_0276;
			IL_0247:
			return (Dictionary<string, Row>)(object)new NullReferenceException();
		}

		private static Row MakeRow(List<string> header, List<string> fields)
		{
			Row row = new Row();
			bool flag = header == null;
			int num = 0;
			int num2 = 0;
			if (!flag)
			{
				while (true)
				{
					if (num2 < header._size)
					{
						string text = header[num];
						if (text == null)
						{
							break;
						}
						string text2 = text.Trim();
						if (text2 == null)
						{
							break;
						}
						string text3 = text2.TrimStart('\ufeff');
						if (text3 == null)
						{
							break;
						}
						if (text3.Length > 0 && text3 != "Line")
						{
							string value = Cell(fields, num);
							if (row == null)
							{
								break;
							}
							((Dictionary<object, object>)(object)row)[(object)text3] = value;
						}
						num++;
						num2 = num;
						continue;
					}
					return row;
				}
			}
			return (Row)(object)new NullReferenceException();
		}

		private static string Cell(List<string> f, int i)
		{
			if (i >= 0)
			{
				if (f != null)
				{
					if (i >= f._size)
					{
						goto IL_0086;
					}
					string text = f[i];
					if (text != null)
					{
						return text.Trim();
					}
				}
				return (string)(object)new NullReferenceException();
			}
			goto IL_0086;
			IL_0086:
			return "";
		}

		private static List<string> ParseLine(string line)
		{
			//IL_0025: Expected Obj, but got I4
			//IL_0190: Expected Obj, but got I4
			//IL_0272: Expected Obj, but got I4
			//IL_0232: Expected Obj, but got I4
			//IL_0240: Expected Obj, but got I4
			//IL_0249: Unknown result type (might be due to invalid IL or missing references)
			//IL_024e: Expected I4, but got Unknown
			//IL_0257: Unknown result type (might be due to invalid IL or missing references)
			//IL_025c: Expected I4, but got Unknown
			List<string> list = new List<string>();
			StringBuilder stringBuilder = new StringBuilder();
			int num = 1;
			object obj = 0;
			int num2 = 0;
			int num3 = 0;
			while (num3 < line.Length)
			{
				char c = line[num2];
				if (obj == null)
				{
					if (c == '"')
					{
						num2++;
						num++;
						obj = 1;
						num3 = num2;
						continue;
					}
					if (c == ',')
					{
						string text = stringBuilder.ToString();
						string item = text.Trim();
						list.Add(item);
						stringBuilder.Length = 0;
						num2++;
						num++;
						num3 = num2;
						continue;
					}
					if (c != '\r')
					{
						goto IL_00c4;
					}
				}
				else
				{
					if (c != '"')
					{
						goto IL_00c4;
					}
					if (num < line.Length)
					{
						char c2 = line[num];
						if (c2 == '"')
						{
							StringBuilder stringBuilder2 = stringBuilder.Append('"');
							object obj2 = num2 + 1;
							object obj3 = num + 1;
							num2 = obj2 + 1;
							num = obj3 + 1;
							num3 = num2;
							continue;
						}
					}
					obj = 0;
				}
				num2++;
				num++;
				num3 = num2;
				continue;
				IL_00c4:
				StringBuilder stringBuilder3 = stringBuilder.Append(c);
				num2++;
				num++;
				num3 = num2;
			}
			string text2 = stringBuilder.ToString();
			string text3 = text2.Trim();
			int version = list._version + 1;
			list._version = version;
			string[] items = list._items;
			if (list._size >= items.Length)
			{
				((List<object>)(object)list).AddWithResize((object)text3);
			}
			else
			{
				int size = list._size + 1;
				list._size = size;
				if (list._size >= items.Length)
				{
					return (List<string>)(object)new IndexOutOfRangeException();
				}
				int num4 = default;
				items[num4] = text3;
			}
			return list;
		}
	}
}
