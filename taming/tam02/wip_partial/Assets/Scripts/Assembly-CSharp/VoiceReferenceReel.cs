using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Text.RegularExpressions;
using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;
using Animation = Spine.Animation;
using AnimationState = Spine.AnimationState;

public class VoiceReferenceReel : MonoBehaviour
{
	private enum Mode
	{
		Reaction = 0,
		FullVoice = 1
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass24_2
	{
		public int group;

		public VoiceReferenceReel _003C_003E4__this;
	}

	[CompilerGenerated]
	private sealed class _003CKaraokeLine_003Ed__34 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public string key;

		public VoiceReferenceReel _003C_003E4__this;

		private BubbleLine _003Cparsed_003E5__2;

		private List<int> _003Cstarts_003E5__3;

		private List<float> _003Ctimes_003E5__4;

		private float _003Cduration_003E5__5;

		private string _003Cunread_003E5__6;

		private int _003ClastShown_003E5__7;

		private float _003Ct_003E5__8;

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
		public _003CKaraokeLine_003Ed__34(int _003C_003E1__state)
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
			//IL_06be: Expected I4, but got I8
			//IL_0c5d: Expected I4, but got Obj
			//IL_078a: Expected Obj, but got I4
			//IL_0841: Expected Obj, but got I4
			//IL_0270: Expected Obj, but got I
			//IL_02ea: Expected Obj, but got I
			//IL_0d64: Expected Obj, but got I4
			//IL_05fc: Expected Obj, but got I4
			//IL_0609: Unknown result type (might be due to invalid IL or missing references)
			//IL_060e: Expected Obj, but got Unknown
			//IL_0644: Expected VT, but got Ref
			//IL_0a35: Expected I4, but got F4
			//IL_0a3d: Expected Obj, but got I4
			//IL_067d: Expected I4, but got I8
			//IL_042b: Expected Obj, but got I
			//IL_046d: Expected Obj, but got I
			//IL_04d9: Unknown result type (might be due to invalid IL or missing references)
			//IL_04de: Expected Obj, but got Unknown
			//IL_0488: Unknown result type (might be due to invalid IL or missing references)
			//IL_048d: Expected Obj, but got Unknown
			VoiceReferenceReel voiceReferenceReel = _003C_003E4__this;
			string text2;
			Animation animation;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				string text = LanguageManager.GetText(key, 0);
				if ((object)_003C_003E4__this != null)
				{
					string source = LineFormat.Format(text, voiceReferenceReel.sampleParts);
					BubbleLine bubbleLine = new BubbleLine(source);
					_003Cparsed_003E5__2 = bubbleLine;
					text2 = _003C_003E4__this.FaceFor(key);
					if (text2 == null)
					{
						animation = null;
						goto IL_0c5d;
					}
					if ((object)voiceReferenceReel.face != null)
					{
						Skeleton skeleton = voiceReferenceReel.face.Skeleton;
						if (skeleton != null && skeleton.data != null)
						{
							Animation animation2 = skeleton.data.FindAnimation(text2);
							bool flag = animation2 != null;
							animation = animation2;
							if (flag)
							{
								goto IL_0191;
							}
							animation = animation2;
							goto IL_0c5d;
						}
					}
				}
				goto IL_0c4f;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__8;
				_003Ct_003E5__8 = num;
				goto IL_0d01;
			}
			goto IL_0d2a;
			IL_0d2a:
			return false;
			IL_0c4f:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0191:
			if ((object)voiceReferenceReel.face != null)
			{
				AnimationState animationState = voiceReferenceReel.face.AnimationState;
				bool flag2 = text2 == null;
				string animationName = "pose1/idle/Default1";
				if (!flag2)
				{
					animationName = text2;
				}
				if (animationState != null)
				{
					bool loop = animation == null;
					TrackEntry trackEntry = animationState.SetAnimation(0, animationName, loop);
					List<int> list = new List<int>();
					if (list != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ rax_v51 (System.Collections.Generic.List`1<System.Int32>)+1C]");
						_ = (nint)0 + (nint)1;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ rax_v51 (System.Collections.Generic.List`1<System.Int32>)+10]");
						object obj = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ rax_v51 (System.Collections.Generic.List`1<System.Int32>)+10]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ rax_v51 (System.Collections.Generic.List`1<System.Int32>)+18]");
							nint num2 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v337 @ rdx_v42+18]");
							if (num2 >= 0)
							{
								list.AddWithResize(0);
							}
							else
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ rax_v51 (System.Collections.Generic.List`1<System.Int32>)+18]");
								object obj2 = (nint)0 + (nint)1;
								_ = 0;
							}
							_003Cstarts_003E5__3 = list;
							if (_003Cparsed_003E5__2 != null)
							{
								string plain = _003Cparsed_003E5__2.Plain;
								if (PhraseBreaks != null)
								{
									if (((Dictionary<object, object>)(object)PhraseBreaks).TryGetValue((object)key, out object value))
									{
										bool flag3 = value == null;
										object obj3 = null;
										object obj4 = null;
										object obj5 = value;
										if (flag3)
										{
											goto IL_0c4f;
										}
										while (true)
										{
											object obj6 = obj4;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v442 @ rcx_v67 (System.Object)+18]");
											if ((nint)obj6 >= 0)
											{
												break;
											}
											if (value != null)
											{
												List<int> list2 = _003Cstarts_003E5__3;
												if (_003Cstarts_003E5__3 != null)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v341 @ rdx_v61 (System.Collections.Generic.List`1<System.Int32>)+18]");
													int index = (int)(-1);
													int num3 = _003Cstarts_003E5__3[index];
													if (plain != null)
													{
														int startIndex = num3 + 1;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ stack_8_v6 (System.Object)+20+v394 @ rbx_v22 (System.Object)*8]");
														int num4 = plain.IndexOf((string)0, startIndex, StringComparison.Ordinal);
														if (num4 <= 0)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ stack_8_v6 (System.Object)+20+v394 @ rbx_v22 (System.Object)*8]");
															string message = "[VoiceReferenceReel] Phrase \"" + (string)0 + "\" not found in " + key;
															Debug.LogWarning(message);
															obj3++;
															obj4 = obj3;
															obj5 = value;
															continue;
														}
														if (_003Cstarts_003E5__3 != null)
														{
															_003Cstarts_003E5__3.Add(num4);
															obj3++;
															obj4 = obj3;
															obj5 = value;
															continue;
														}
													}
												}
											}
											goto IL_0c4f;
										}
									}
									List<float> list3 = _003C_003E4__this.PhraseTimes(key, _003Cstarts_003E5__3);
									_003Ctimes_003E5__4 = list3;
									List<float> list4 = _003Ctimes_003E5__4;
									if (_003Ctimes_003E5__4 != null)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v344 @ rdx_v50 (System.Collections.Generic.List`1<System.Single>)+18]");
										int index2 = (int)(-1);
										float num5 = _003Ctimes_003E5__4[index2];
										if (_003Cparsed_003E5__2 != null)
										{
											int length = _003Cparsed_003E5__2.Length;
											List<int> list5 = _003Cstarts_003E5__3;
											if (_003Cstarts_003E5__3 != null)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v346 @ rdx_v54 (System.Collections.Generic.List`1<System.Int32>)+18]");
												int index3 = (int)(-1);
												int num6 = _003Cstarts_003E5__3[index3];
												object obj7 = length - num6;
												object obj8 = obj7 * voiceReferenceReel.karaokeSecondsPerChar;
												float num7 = (float)obj8 + num5;
												float num8 = num7 + voiceReferenceReel.holdAfterSpoken;
												_003Cduration_003E5__5 = num8;
												object obj9 = default;
												string text3 = ColorUtility.ToHtmlStringRGBA((Color)(&obj9));
												string text4 = "#" + text3;
												_003Cunread_003E5__6 = text4;
												_003ClastShown_003E5__7 = -1;
												_003Ct_003E5__8 = 0f;
												goto IL_0d01;
											}
										}
									}
								}
							}
						}
					}
				}
			}
			goto IL_0c4f;
			IL_0e15:
			if (!(_003Ct_003E5__8 < _003Cduration_003E5__5))
			{
				if ((object)_003C_003E4__this == null || (object)voiceReferenceReel.line == null)
				{
					goto IL_0c4f;
				}
				voiceReferenceReel.line.text = "";
				goto IL_0d2a;
			}
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
			IL_0c5d:
			string message2 = "[VoiceReferenceReel] No face animation for " + key;
			Debug.LogWarning(message2);
			goto IL_0191;
			IL_0d01:
			List<int> list6 = _003Cstarts_003E5__3;
			if (_003Cstarts_003E5__3 != null)
			{
				int num9 = 0;
				int num10 = 0;
				object obj10 = null;
				while (true)
				{
					object obj11 = obj10;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v417 @ rax_v8 (System.Collections.Generic.List`1<System.Int32>)+18]");
					if ((nint)obj11 >= 0)
					{
						break;
					}
					if (_003Ctimes_003E5__4 != null)
					{
						float num11 = _003Ctimes_003E5__4[num10];
						if (num11 > _003Ct_003E5__8)
						{
							break;
						}
						List<int> list7 = _003Cstarts_003E5__3;
						if (_003Cstarts_003E5__3 != null)
						{
							object obj12 = num10 + 1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v448 @ rcx_v19 (System.Collections.Generic.List`1<System.Int32>)+18]");
							int num12;
							if ((nint)obj12 < 0)
							{
								int index4 = num10 + 1;
								num12 = _003Cstarts_003E5__3[index4];
							}
							else
							{
								if (_003Cparsed_003E5__2 == null)
								{
									goto IL_0c4f;
								}
								num12 = _003Cparsed_003E5__2.Length;
							}
							List<float> list8 = _003Ctimes_003E5__4;
							if (_003Ctimes_003E5__4 != null)
							{
								object obj13 = num10 + 1;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v450 @ rcx_v21 (System.Collections.Generic.List`1<System.Single>)+18]");
								float num14;
								if ((nint)obj13 < 0)
								{
									int index5 = num10 + 1;
									float num13 = _003Ctimes_003E5__4[index5];
									num14 = num13;
								}
								else
								{
									num14 = _003Cduration_003E5__5;
								}
								if (_003Ctimes_003E5__4 != null)
								{
									float num15 = _003Ctimes_003E5__4[num10];
									float num16 = num14 - num15;
									if (_003Cstarts_003E5__3 != null)
									{
										int num17 = _003Cstarts_003E5__3[num10];
										if ((object)_003C_003E4__this != null)
										{
											if (0.01f > num16)
											{
												num16 = 0.01f;
											}
											object obj14 = num12 - num17;
											float num18 = (float)obj14 * voiceReferenceReel.karaokeSecondsPerChar;
											if (!(num16 > num18))
											{
												num18 = num16;
											}
											if (_003Cstarts_003E5__3 != null)
											{
												int num19 = _003Cstarts_003E5__3[num10];
												if (_003Cstarts_003E5__3 != null)
												{
													int num20 = _003Cstarts_003E5__3[num10];
													if (_003Ctimes_003E5__4 != null)
													{
														float num21 = _003Ctimes_003E5__4[num10];
														float num22 = _003Ct_003E5__8 - num21;
														float num23 = num22 / num18;
														if (0f > num23 || num23 > 1f)
														{
														}
														float num24 = _003Ctimes_003E5__4[0];
														num10++;
														float num25 = (float)num19 + num24;
														list6 = _003Cstarts_003E5__3;
														if (_003Cstarts_003E5__3 != null)
														{
															num9 = (int)num25;
															obj10 = num10;
															continue;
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
					goto IL_0c4f;
				}
				if (num9 == _003ClastShown_003E5__7)
				{
					goto IL_0e15;
				}
				if ((object)_003C_003E4__this != null && (object)voiceReferenceReel.line != null)
				{
					int fontSize = voiceReferenceReel.line.fontSize;
					if (_003Cparsed_003E5__2 != null)
					{
						string color = default;
						string text5 = _003Cparsed_003E5__2.Build(0, num9, fontSize, color);
						if (_003Cparsed_003E5__2 != null)
						{
							int length2 = _003Cparsed_003E5__2.Length;
							if ((object)voiceReferenceReel.line != null)
							{
								int fontSize2 = voiceReferenceReel.line.fontSize;
								string text6 = _003Cparsed_003E5__2.Build(num9, length2, fontSize2, color);
								string text7 = text5 + text6;
								voiceReferenceReel.line.text = text7;
								_003ClastShown_003E5__7 = num9;
								goto IL_0e15;
							}
						}
					}
				}
			}
			goto IL_0c4f;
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
	private sealed class _003CPlayFullVoiceLine_003Ed__31 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public VoiceReferenceReel _003C_003E4__this;

		public string title;

		public string[] keys;

		public int i;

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
		public _003CPlayFullVoiceLine_003Ed__31(int _003C_003E1__state)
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
			//IL_0085: Expected I4, but got I8
			//IL_058f: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0070: Expected I4, but got I8
			//IL_005b: Expected I4, but got I8
			//IL_024f: Expected Obj, but got I4
			//IL_0384: Unknown result type (might be due to invalid IL or missing references)
			//IL_0389: Expected Obj, but got Unknown
			VoiceReferenceReel voiceReferenceReel = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			bool result;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					bool flag2 = (nint)obj != 1;
					result = false;
					if (!flag2)
					{
						_003C_003E1__state = -1;
						return false;
					}
					goto IL_057c;
				}
				_003C_003E1__state = -1;
				return false;
			}
			_003C_003E1__state = -1;
			string[] array6;
			if ((object)_003C_003E4__this != null)
			{
				string[] array = keys;
				if (keys != null)
				{
					int num = i;
					string text = _003C_003E4__this.Small(array[num]);
					string text2 = title + "\n" + text;
					if ((object)voiceReferenceReel.label != null)
					{
						voiceReferenceReel.label.text = text2;
						string[] array2 = keys;
						if (keys != null)
						{
							int num2 = i;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A673A]");
							if ((nint)0 == 0)
							{
								_ = 1;
							}
							if (array2[num2] != null)
							{
								string[] array3;
								if (array2[num2].EndsWith("_player"))
								{
									array3 = keys;
								}
								else
								{
									bool flag3 = array2[num2] == "end_rage_follow";
									array3 = keys;
									if (!flag3)
									{
										if (keys == null)
										{
											goto IL_0581;
										}
										int num3 = i;
										_003C_003E2__current = new _003CKaraokeLine_003Ed__34(0)
										{
											_003C_003E1__state = 0,
											_003C_003E4__this = _003C_003E4__this,
											key = array3[num3]
										};
										_003C_003E1__state = 1;
										goto IL_0666;
									}
								}
								object obj2 = i + 1;
								if (array3 != null)
								{
									while (true)
									{
										if ((nint)obj2 < array3.Length)
										{
											string[] array4 = keys;
											if (keys == null)
											{
												break;
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A673A]");
											if ((nint)0 == 0)
											{
												_ = 1;
											}
											if (array4[obj2] == null)
											{
												break;
											}
											if (array4[obj2].EndsWith("_player"))
											{
												array3 = keys;
											}
											else
											{
												bool flag4 = array4[obj2] == "end_rage_follow";
												string[] array5 = keys;
												bool flag5 = !flag4;
												array3 = keys;
												if (flag5)
												{
													if (keys == null)
													{
														break;
													}
													string text3 = _003C_003E4__this.FaceFor(array5[obj2]);
													if (text3 != null)
													{
														if ((object)voiceReferenceReel.face == null)
														{
															break;
														}
														AnimationState animationState = voiceReferenceReel.face.AnimationState;
														if (animationState == null)
														{
															break;
														}
														TrackEntry trackEntry = animationState.SetAnimation(0, text3, loop: false);
														if (trackEntry == null)
														{
															break;
														}
														trackEntry.timeScale = 0f;
													}
													goto IL_05b5;
												}
											}
											obj2++;
											if (array3 == null)
											{
												break;
											}
											continue;
										}
										goto IL_05b5;
										IL_05b5:
										array6 = keys;
										if (keys == null)
										{
											break;
										}
										goto IL_04a2;
									}
								}
							}
						}
					}
				}
			}
			goto IL_0581;
			IL_04a2:
			int num4 = i;
			_003C_003E2__current = new _003CPlayerLine_003Ed__33(0)
			{
				_003C_003E1__state = 0,
				_003C_003E4__this = _003C_003E4__this,
				key = array6[num4]
			};
			_003C_003E1__state = 2;
			goto IL_0666;
			IL_0581:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0666:
			result = true;
			goto IL_057c;
			IL_057c:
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
	private sealed class _003CPlayReaction_003Ed__30 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public VoiceReferenceReel _003C_003E4__this;

		public int group;

		public string key;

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
		public _003CPlayReaction_003Ed__30(int _003C_003E1__state)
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
			//IL_02cd: Expected I4, but got I8
			//IL_0334: Expected I4, but got Obj
			VoiceReferenceReel voiceReferenceReel = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					string text = _003C_003E4__this.ReactionLabel(group, key);
					if ((object)voiceReferenceReel.label != null)
					{
						voiceReferenceReel.label.text = text;
						string text2 = _003C_003E4__this.FaceFor(key);
						if (text2 == null)
						{
							string message = "[VoiceReferenceReel] No face animation for " + key;
							Debug.LogWarning(message);
						}
						if ((object)voiceReferenceReel.face != null)
						{
							AnimationState animationState = voiceReferenceReel.face.AnimationState;
							bool flag = text2 == null;
							string animationName = "pose1/idle/Default1";
							if (!flag)
							{
								animationName = text2;
							}
							if (animationState != null)
							{
								bool loop = text2 == null;
								TrackEntry trackEntry = animationState.SetAnimation(0, animationName, loop);
								string text3 = LanguageManager.GetText(key, 0);
								string source = LineFormat.Format(text3, voiceReferenceReel.sampleParts);
								BubbleLine bubbleLine = new BubbleLine(source);
								if (bubbleLine != null)
								{
									int length = bubbleLine.Length;
									if ((object)voiceReferenceReel.line != null)
									{
										int fontSize = voiceReferenceReel.line.fontSize;
										string text4 = bubbleLine.Build(length, fontSize);
										if ((object)voiceReferenceReel.line != null)
										{
											voiceReferenceReel.line.text = text4;
											WaitForSeconds waitForSeconds = new WaitForSeconds(voiceReferenceReel.lineSeconds);
											_003C_003E2__current = waitForSeconds;
											_003C_003E1__state = 1;
											return true;
										}
									}
								}
							}
						}
					}
				}
				goto IL_0326;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null || (object)voiceReferenceReel.line == null)
				{
					goto IL_0326;
				}
				voiceReferenceReel.line.text = "";
			}
			return false;
			IL_0326:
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
	private sealed class _003CPlayerLine_003Ed__33 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public VoiceReferenceReel _003C_003E4__this;

		public string key;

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
		public _003CPlayerLine_003Ed__33(int _003C_003E1__state)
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
			//IL_019d: Expected I4, but got I8
			//IL_0204: Expected I4, but got Obj
			VoiceReferenceReel voiceReferenceReel = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (!(voiceReferenceReel.playerLine != null))
					{
						goto IL_0230;
					}
					string text = LanguageManager.GetText(key, 0);
					BubbleLine bubbleLine = new BubbleLine(text);
					if (bubbleLine != null)
					{
						int length = bubbleLine.Length;
						if ((object)voiceReferenceReel.playerLine != null)
						{
							int fontSize = voiceReferenceReel.playerLine.fontSize;
							string text2 = bubbleLine.Build(length, fontSize);
							if ((object)voiceReferenceReel.playerLine != null)
							{
								voiceReferenceReel.playerLine.text = text2;
								WaitForSeconds waitForSeconds = new WaitForSeconds(voiceReferenceReel.lineSeconds);
								_003C_003E2__current = waitForSeconds;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
				}
				goto IL_01f6;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null || (object)voiceReferenceReel.playerLine == null)
				{
					goto IL_01f6;
				}
				voiceReferenceReel.playerLine.text = "";
			}
			goto IL_0230;
			IL_0230:
			return false;
			IL_01f6:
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
	private sealed class _003CRun_003Ed__26 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public IEnumerator item;

		public VoiceReferenceReel _003C_003E4__this;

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
		public _003CRun_003Ed__26(int _003C_003E1__state)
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
			//IL_0047: Expected I4, but got I8
			//IL_0089: Expected I4, but got I8
			//IL_00cb: Expected I4, but got Obj
			VoiceReferenceReel voiceReferenceReel = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E2__current = item;
				_003C_003E1__state = -1;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				voiceReferenceReel.running = null;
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
	private sealed class _003CStart_003Ed__24 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public VoiceReferenceReel _003C_003E4__this;

		private List<(string label, Func<IEnumerator> play)> _003Citems_003E5__2;

		private int _003Cindex_003E5__3;

		private int _003Clast_003E5__4;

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
		public _003CStart_003Ed__24(int _003C_003E1__state)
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
			//IL_0451: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_0419: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_03d3: Expected I4, but got I8
			//IL_0048: Unknown result type (might be due to invalid IL or missing references)
			//IL_004d: Expected Obj, but got Unknown
			//IL_0345: Expected I4, but got I8
			//IL_037c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0381: Expected Obj, but got Unknown
			//IL_039b: Expected Obj, but got I
			//IL_0c2d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c32: Expected I4, but got Unknown
			//IL_008a: Expected I4, but got I8
			//IL_0e26: Expected Obj, but got I4
			//IL_0df9: Expected Obj, but got I4
			//IL_05e1: Expected Obj, but got I4
			//IL_0e0c: Expected I4, but got Obj
			//IL_090b: Expected Obj, but got I
			//IL_092d: Expected Obj, but got I
			//IL_0942: Expected Obj, but got I
			//IL_0b6d: Expected I4, but got I8
			//IL_06d3: Expected Obj, but got I
			//IL_06fd: Expected Obj, but got I
			//IL_071b: Expected Obj, but got I4
			//IL_0869: Expected Obj, but got I
			//IL_087f: Expected Obj, but got I
			//IL_0ab0: Expected Obj, but got I
			//IL_0ac6: Expected Obj, but got I
			//IL_0bb3: Unknown result type (might be due to invalid IL or missing references)
			//IL_0bb8: Expected Obj, but got Unknown
			//IL_0bd2: Expected Obj, but got I
			//IL_02a8: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ad: Expected Obj, but got Unknown
			//IL_02c7: Expected Obj, but got I
			//IL_0786: Expected Obj, but got I
			//IL_07e0: Unknown result type (might be due to invalid IL or missing references)
			//IL_07e5: Expected VT, but got Unknown
			//IL_07f7: Expected native int or pointer, but got VT
			//IL_080a: Unknown result type (might be due to invalid IL or missing references)
			//IL_080f: Expected Obj, but got Unknown
			//IL_0833: Expected Obj, but got I
			//IL_0843: Expected Obj, but got I
			//IL_084c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0851: Expected Obj, but got Unknown
			//IL_0a27: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a2c: Expected VT, but got Unknown
			//IL_0a3e: Expected native int or pointer, but got VT
			//IL_0a61: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a66: Expected Obj, but got Unknown
			//IL_0a8a: Expected Obj, but got I
			VoiceReferenceReel voiceReferenceReel = _003C_003E4__this;
			_ = 0;
			bool flag = _003C_003E1__state == 0;
			int num2;
			object obj15 = default;
			int num8;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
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
								goto IL_0cb9;
							}
							_003C_003E1__state = -1;
							if (Input.GetKeyDown(KeyCode.Space) || Input.GetKeyDown(KeyCode.RightArrow) || Input.GetKeyDown(KeyCode.Return) || Input.GetMouseButtonDown(0))
							{
								List<(string, Func<IEnumerator>)> list = _003Citems_003E5__2;
								int num = _003Cindex_003E5__3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v266 @ rax_v185 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
								if ((nint)num < (nint)0)
								{
									num2 = _003Cindex_003E5__3;
									goto IL_0cc7;
								}
							}
							if (!Input.GetKeyDown(KeyCode.LeftArrow))
							{
								if (Input.GetKeyDown(KeyCode.R) && _003Clast_003E5__4 >= 0)
								{
									num2 = _003Clast_003E5__4;
									goto IL_0d09;
								}
								goto IL_0d81;
							}
							bool flag2 = _003Clast_003E5__4 < 0;
							int num3 = ((_003Clast_003E5__4 < 0) ? _003Cindex_003E5__3 : _003Clast_003E5__4);
							int num4 = num3 - 1;
							num2 = 0;
							if (!flag2)
							{
								num2 = num4;
							}
							goto IL_0cc7;
						}
						_ = _003Cindex_003E5__3;
						int num5 = _003Cindex_003E5__3 + 1;
						_003Cindex_003E5__3 = num5;
						_003C_003E1__state = -1;
						goto IL_0e8d;
					}
					_003C_003E1__state = -1;
					WaitForSeconds waitForSeconds = new WaitForSeconds(voiceReferenceReel.gap);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 3;
					goto IL_0da6;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num6 = _003Ct_003E5__5 - deltaTime;
				_003Ct_003E5__5 = num6;
			}
			else
			{
				_003C_003E1__state = -1;
				Font font = LanguageManager.GetFont(0);
				if (font != null)
				{
					voiceReferenceReel.line.font = font;
					voiceReferenceReel.label.font = font;
				}
				voiceReferenceReel.line.supportRichText = true;
				voiceReferenceReel.line.text = "";
				if (voiceReferenceReel.playerLine != null)
				{
					if (font != null)
					{
						voiceReferenceReel.playerLine.font = font;
					}
					voiceReferenceReel.playerLine.supportRichText = true;
					voiceReferenceReel.playerLine.text = "";
					Transform transform = voiceReferenceReel.playerLine.transform;
					Transform parent = transform.parent;
					GameObject gameObject = parent.gameObject;
					object obj4 = voiceReferenceReel.mode - 1;
					bool active = obj4 == null;
					gameObject.SetActive(active);
				}
				voiceReferenceReel.SetUpFace();
				List<(string, Func<IEnumerator>)> list2 = new List<(string, Func<IEnumerator>)>();
				_003Citems_003E5__2 = list2;
				if (voiceReferenceReel.mode != Mode.FullVoice)
				{
					(int, string[])[] array = Groups;
					_ = Groups;
					object obj5 = 0;
					while ((nint)obj5 < array.Length)
					{
						_003C_003Ec__DisplayClass24_2 obj6 = new _003C_003Ec__DisplayClass24_2();
						obj6._003C_003E4__this = voiceReferenceReel;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+20]");
						if ((nint)0 < (nint)array.Length)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+20]");
							object obj7 = (nint)0 + (nint)2;
							object obj8 = obj7 + obj7;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v189 @ rdi_v20 (System.ValueTuple`2<System.Int32, System.String[]>[])+v1921 @ rax_v108*8]");
							_ = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-38]");
							object obj9 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v189 @ rdi_v20 (System.ValueTuple`2<System.Int32, System.String[]>[])+v1921 @ rax_v108*8]");
							obj6.group = 0;
							object obj10 = 0;
							_003C_003Ec__DisplayClass24_2 obj11 = obj6;
							while (true)
							{
								object obj12 = obj10;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ r15_v18+18]");
								if ((nint)obj12 >= 0)
								{
									break;
								}
								_003C_003Ec__DisplayClass24_2 obj13 = obj11;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ r15_v18+20+v150 @ r14_v21*8]");
								string key = (string)0;
								_003C_003Ec__DisplayClass24_2 obj14 = obj13;
								_ = _003Citems_003E5__2;
								string item = voiceReferenceReel.ReactionLabel(obj14.group, key);
								Func<IEnumerator> item2 = () =>
								{
									_003C_003Ec__DisplayClass24_2 obj25 = obj13;
									return (IEnumerator)((obj13 != null && (object)obj25._003C_003E4__this != null) ? ((object)new _003CPlayReaction_003Ed__30(0)
									{
										_003C_003E1__state = 0,
										_003C_003E4__this = obj25._003C_003E4__this,
										group = obj25.group,
										key = key
									}) : ((object)new NullReferenceException()));
								};
								(string, Func<IEnumerator>) tuple = ((string, Func<IEnumerator>))(obj15 - 80);
								_ = 0;
								System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple, (item, item2));
								string item3 = (string)(obj15 - 64);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-50]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+30]");
								System.Runtime.CompilerServices.Unsafe.Write(null, (item3, (Func<IEnumerator>)0));
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+38]");
								obj11 = (_003C_003Ec__DisplayClass24_2)0;
								obj10++;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-60]");
							array = ((int, string[])[])0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+20]");
							obj5 = (nint)0 + (nint)1;
							continue;
						}
						goto IL_0dfe;
					}
				}
				else
				{
					(string, string[])[] array2 = FullVoice;
					_ = FullVoice;
					object obj16 = 0;
					while ((nint)obj16 < array2.Length)
					{
						VoiceReferenceReel voiceReferenceReel2 = voiceReferenceReel;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+20]");
						if ((nint)0 < (nint)array2.Length)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+20]");
							object obj17 = (nint)0 + (nint)2;
							object obj18 = obj17 + obj17;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v227 @ rbx_v21 (System.ValueTuple`2<System.String, System.String[]>[])+v1926 @ rax_v77*8]");
							string title = (string)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v227 @ rbx_v21 (System.ValueTuple`2<System.String, System.String[]>[])+8+v1926 @ rax_v77*8]");
							string[] keys = (string[])0;
							int num7 = 0;
							while (true)
							{
								string[] array3 = keys;
								if (num7 >= array3.Length)
								{
									break;
								}
								int at = num7;
								_ = _003Citems_003E5__2;
								string[] array4 = keys;
								string text = voiceReferenceReel.Small(array4[num7]);
								string item4 = title + "\n" + text;
								Func<IEnumerator> item5 = () =>
								{
									_003C_003Ec__DisplayClass24_0 obj25;
									return (IEnumerator)((obj25 != null && (object)voiceReferenceReel2 != null) ? ((object)new _003CPlayFullVoiceLine_003Ed__31(0)
									{
										_003C_003E1__state = 0,
										_003C_003E4__this = voiceReferenceReel2,
										title = title,
										keys = keys,
										i = at
									}) : ((object)new NullReferenceException()));
								};
								(string, Func<IEnumerator>) tuple2 = ((string, Func<IEnumerator>))(obj15 - 80);
								_ = 0;
								System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple2, (item4, item5));
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-50]");
								num8 = 0;
								string item6 = (string)(obj15 - 64);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-50]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+30]");
								System.Runtime.CompilerServices.Unsafe.Write(null, (item6, (Func<IEnumerator>)0));
								num7++;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+38]");
							array2 = ((string, string[])[])0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp+20]");
							obj16 = (nint)0 + (nint)1;
							continue;
						}
						goto IL_0dfe;
					}
				}
				List<(string, Func<IEnumerator>)> list3 = _003Citems_003E5__2;
				int num9 = voiceReferenceReel.startIndex;
				if (voiceReferenceReel.startIndex >= 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v322 @ rcx_v46 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
					int num10 = (int)(-1);
					if (num9 > num10)
					{
						num9 = num10;
					}
				}
				else
				{
					num9 = 0;
				}
				_003Cindex_003E5__3 = num9;
				if (!voiceReferenceReel.autoPlay)
				{
					_003Clast_003E5__4 = -1;
					goto IL_0d81;
				}
				_003Ct_003E5__5 = voiceReferenceReel.startDelay;
			}
			bool flag3 = !(_003Ct_003E5__5 > 0f);
			num8 = 0;
			if (!flag3)
			{
				double num11 = Math.Ceiling(_003Ct_003E5__5);
				int num12 = obj15 + 32;
				string text2 = ((int*)num12)->ToString();
				voiceReferenceReel.label.text = text2;
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				goto IL_0da6;
			}
			goto IL_0e8d;
			IL_0da6:
			return true;
			IL_0dfe:
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (byte)(int)ex != 0;
			IL_0d81:
			if (voiceReferenceReel.running == null)
			{
				List<(string, Func<IEnumerator>)> list4 = _003Citems_003E5__2;
				int num13 = _003Cindex_003E5__3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v290 @ rax_v36 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
				string text3;
				if ((nint)num13 < (nint)0)
				{
					object obj19 = obj15 - 64;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
					text3 = (string)0;
				}
				else
				{
					text3 = "END";
				}
				voiceReferenceReel.label.text = text3;
			}
			_003C_003E2__current = null;
			_003C_003E1__state = 4;
			goto IL_0da6;
			IL_0cc7:
			if (num2 >= 0)
			{
				goto IL_0d09;
			}
			goto IL_0d81;
			IL_0cb9:
			return false;
			IL_0d09:
			if (voiceReferenceReel.running != null)
			{
				voiceReferenceReel.StopCoroutine(voiceReferenceReel.running);
			}
			voiceReferenceReel.running = null;
			voiceReferenceReel.line.text = "";
			if (voiceReferenceReel.playerLine != null)
			{
				voiceReferenceReel.playerLine.text = "";
			}
			int num14 = num2 + 1;
			_003Clast_003E5__4 = num2;
			_003Cindex_003E5__3 = num14;
			object obj20 = obj15 - 80;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-48]");
			object obj21 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v303 @ rcx_v116+18] (should have been resolved before IL gen)");
			IEnumerator item7 = default;
			Coroutine running = voiceReferenceReel.StartCoroutine(new _003CRun_003Ed__26(0)
			{
				_003C_003E1__state = 0,
				_003C_003E4__this = voiceReferenceReel,
				item = item7
			});
			voiceReferenceReel.running = running;
			goto IL_0d81;
			IL_0e8d:
			List<(string, Func<IEnumerator>)> list5 = _003Citems_003E5__2;
			int num15 = _003Cindex_003E5__3;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rax_v3 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
			if ((nint)num15 < (nint)0)
			{
				object obj22 = obj15 - 64;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-38]");
				object obj23 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v306 @ rcx_v6+18] (should have been resolved before IL gen)");
				object obj24 = default;
				_003C_003E2__current = obj24;
				_003C_003E1__state = 2;
				goto IL_0da6;
			}
			voiceReferenceReel.label.text = "END";
			goto IL_0cb9;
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

	[SerializeField]
	private Mode mode;

	[SerializeField]
	private SkeletonGraphic face;

	[SerializeField]
	private Text line;

	[SerializeField]
	private Text playerLine;

	[SerializeField]
	private Text label;

	[Tooltip("Off: one item per key, also while playing (Space / Right / Enter / click = next, Left = previous, R = replay). On: play everything in a row")]
	[SerializeField]
	private bool autoPlay = true;

	[Tooltip("Item to start from (0 = first). Reaction: one line per item, FullVoice: one conversation per item")]
	[SerializeField]
	private int startIndex;

	[Tooltip("Auto play: seconds before the first item (time to start the screen recording)")]
	[SerializeField]
	private float startDelay = 3f;

	[Tooltip("Seconds each line stays on screen (shown all at once, no typing)")]
	[SerializeField]
	private float lineSeconds = 2f;

	[Tooltip("Pause between lines")]
	[SerializeField]
	private float gap = 0.3f;

	[Tooltip("Part name put into {0}")]
	[SerializeField]
	private string sampleParts = "肩";

	[Tooltip("Full voice: seconds the line stays after the last character is filled (the face animation is cut there)")]
	[SerializeField]
	private float holdAfterSpoken;

	[Tooltip("Full voice: pause between phrases that have no start time of their own")]
	[SerializeField]
	private float phrasePause;

	[Tooltip("Full voice: seconds per character while the karaoke color fills (a phrase never runs past the next phrase start)")]
	[SerializeField]
	private float karaokeSecondsPerChar;

	[Tooltip("Full voice: color of the part not read yet")]
	[SerializeField]
	private Color unreadColor;

	private const int Japanese = 0;

	private static readonly string[] GroupNames;

	private static readonly (int group, string[] keys)[] Groups;

	private static readonly (string title, string[] keys)[] FullVoice;

	private static readonly Dictionary<string, string[]> PhraseBreaks;

	private static readonly Dictionary<string, float[]> PhraseStarts;

	private const string IdleFace = "pose1/idle/Default1";

	private readonly Dictionary<string, string> faceByName;

	private Coroutine running;

	[IteratorStateMachine(typeof(_003CStart_003Ed__24))]
	private IEnumerator Start()
	{
		_003CStart_003Ed__24 obj = new _003CStart_003Ed__24(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CRun_003Ed__26))]
	private IEnumerator Run(IEnumerator item)
	{
		_003CRun_003Ed__26 obj = new _003CRun_003Ed__26(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.item = item;
		return obj;
	}

	private void StopRunning()
	{
		//IL_0077: Expected I, but got Obj
		//IL_0087: Expected Obj, but got I
		//IL_0097: Expected Obj, but got I
		if (running != null)
		{
			StopCoroutine(running);
		}
		running = null;
		line.text = "";
		if (playerLine != null)
		{
			Text text = playerLine;
			nint num = (nint)text;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r8_v6 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v151 @ r8_v6 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
			object obj2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v135 @ rax_v10 (should have been resolved before IL gen)");
		}
	}

	private string Small(string text)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6736]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if ((object)label != null)
		{
			int fontSize = label.fontSize;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			return $"<size={arg}>{text}</size>";
		}
		return (string)(object)new NullReferenceException();
	}

	private string ReactionLabel(int group, string key)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		string[] groupNames = GroupNames;
		if (group < groupNames.Length)
		{
			string arg = Small(key);
			object arg2 = default;
			return $"{arg2}  {groupNames[group]}\n{arg}";
		}
		return (string)(object)new IndexOutOfRangeException();
	}

	[IteratorStateMachine(typeof(_003CPlayReaction_003Ed__30))]
	private IEnumerator PlayReaction(int group, string key)
	{
		_003CPlayReaction_003Ed__30 obj = new _003CPlayReaction_003Ed__30(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.group = group;
		obj.key = key;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CPlayFullVoiceLine_003Ed__31))]
	private IEnumerator PlayFullVoiceLine(string title, string[] keys, int i)
	{
		_003CPlayFullVoiceLine_003Ed__31 obj = new _003CPlayFullVoiceLine_003Ed__31(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.title = title;
		obj.keys = keys;
		obj.i = i;
		return obj;
	}

	private static bool IsPlayer(string key)
	{
		//IL_0089: Expected I4, but got Obj
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A673A]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (key != null)
		{
			if (key.EndsWith("_player"))
			{
				return true;
			}
			return key == "end_rage_follow";
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	[IteratorStateMachine(typeof(_003CPlayerLine_003Ed__33))]
	private IEnumerator PlayerLine(string key)
	{
		_003CPlayerLine_003Ed__33 obj = new _003CPlayerLine_003Ed__33(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.key = key;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CKaraokeLine_003Ed__34))]
	private IEnumerator KaraokeLine(string key)
	{
		_003CKaraokeLine_003Ed__34 obj = new _003CKaraokeLine_003Ed__34(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.key = key;
		return obj;
	}

	private List<float> PhraseTimes(string key, List<int> starts)
	{
		//IL_0103: Expected I4, but got Obj
		//IL_0197: Expected Obj, but got I4
		//IL_01a1: Unknown result type (might be due to invalid IL or missing references)
		//IL_01a6: Expected Obj, but got Unknown
		//IL_0131: Expected F4, but got I4
		//IL_025f: Expected Obj, but got I4
		//IL_0202: Expected F4, but got I
		//IL_0237: Expected F4, but got I
		bool flag = ((Dictionary<object, object>)(object)PhraseStarts).TryGetValue((object)key, out object value);
		List<float> list2;
		object obj;
		if (value != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ stack_-40_v4 (System.Object)+18]");
			nint num = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [starts @ r8 (System.Collections.Generic.List`1<System.Int32>)+18]");
			if (num != 0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				object arg2 = default;
				string text = $"[VoiceReferenceReel] {key}: {arg} start times for {arg2} phrases, using speech pace";
				Debug.LogWarning(text);
				List<float> list = new List<float>();
				list2 = list;
				string text2 = text;
				value = null;
				obj = null;
				goto IL_00f6;
			}
		}
		List<float> list3 = new List<float>();
		list2 = list3;
		obj = null;
		goto IL_00f6;
		IL_00f6:
		object obj2 = null;
		int num2 = (int)obj;
		while (true)
		{
			object obj3 = obj2;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [starts @ r8 (System.Collections.Generic.List`1<System.Int32>)+18]");
			if ((nint)obj3 < 0)
			{
				float item;
				if (num2 == 0)
				{
					item = 0f;
				}
				else
				{
					int index = num2 - 1;
					float num3 = list2[index];
					int num4 = starts[num2];
					int index2 = num2 - 1;
					int num5 = starts[index2];
					string text2 = (string)(num4 - num5);
					object obj4 = text2 * karaokeSecondsPerChar;
					float num6 = (float)obj4 + num3;
					item = num6 + phrasePause;
				}
				if (false)
				{
					int num7 = num2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ stack_-40_v4 (System.Object)+18]");
					if ((nint)num7 >= (nint)0)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ stack_-40_v4 (System.Object)+20+v138 @ rdi_v5 (System.Int32)*4]");
					float num3 = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ stack_-40_v4 (System.Object)+20+v138 @ rdi_v5 (System.Int32)*4]");
					if ((nint)0 >= (nint)0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ stack_-40_v4 (System.Object)+20+v138 @ rdi_v5 (System.Int32)*4]");
						item = 0f;
					}
				}
				list2.Add(item);
				num2++;
				obj2 = num2;
				continue;
			}
			return list2;
		}
		return (List<float>)(object)new IndexOutOfRangeException();
	}

	private unsafe void SetUpFace()
	{
		//IL_0216: Expected VT, but got Ref
		//IL_025f: Expected Obj, but got I
		//IL_02d4: Expected Obj, but got I
		//IL_02fb: Expected Obj, but got I
		//IL_031f: Expected Obj, but got I
		Skeleton skeleton = face.Skeleton;
		Slot slot = skeleton.FindSlot("BG");
		if (slot != null)
		{
			skeleton.SetAttachment("BG", "BG1");
		}
		Slot slot2 = skeleton.FindSlot("body");
		if (slot2 != null)
		{
			skeleton.SetAttachment("body", "bodyF");
		}
		Slot slot3 = skeleton.FindSlot("pillow");
		if (slot3 != null)
		{
			skeleton.SetAttachment("pillow", null);
		}
		Slot slot4 = skeleton.FindSlot("top");
		if (slot4 != null)
		{
			skeleton.SetAttachment("top", "F_top1");
		}
		Slot slot5 = skeleton.FindSlot("bottom");
		if (slot5 != null)
		{
			skeleton.SetAttachment("bottom", null);
		}
		AnimationState animationState = face.AnimationState;
		TrackEntry trackEntry = animationState.SetAnimation(0, "pose1/idle/Default1", loop: true);
		GameObject gameObject = face.gameObject;
		FacePartTransitions facePartTransitions = gameObject.AddComponent<FacePartTransitions>();
		facePartTransitions.Init(face);
		SkeletonData data = skeleton.data;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180ED5740");
		ExposedList<object>.Enumerator enumerator = default;
		object obj = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag = obj == null;
				ExposedList<object>.Enumerator enumerator2 = (ExposedList<object>.Enumerator)(&enumerator);
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v441 @ stack_-30+10]");
					if ((nint)0 != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v441 @ stack_-30+10]");
						if (((string)0).StartsWith("New/"))
						{
							if (obj == null)
							{
								throw new NullReferenceException();
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v441 @ stack_-30+10]");
							if ((nint)0 == 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v441 @ stack_-30+10]");
							int num = ((string)0).LastIndexOf('/');
							int num2 = num + 1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v441 @ stack_-30+10]");
							string key = ((string)0).Substring(num2);
							Dictionary<string, string> dictionary = faceByName;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v441 @ stack_-30+10]");
							((Dictionary<object, object>)(object)dictionary)[(object)key] = 0;
						}
						continue;
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((ExposedList<Animation>.Enumerator*)(&enumerator))->Dispose();
			return;
		}
		throw new NullReferenceException();
	}

	private static void SetIfSlotExists(Skeleton skeleton, string slot, string attachment)
	{
		Slot slot2 = skeleton.FindSlot(slot);
		if (slot2 != null)
		{
			skeleton.SetAttachment(slot, attachment);
		}
	}

	private unsafe string FaceFor(string key)
	{
		if (faceByName != null)
		{
			if (((Dictionary<object, object>)(object)faceByName).TryGetValue((object)key, out object value))
			{
				return (string)value;
			}
			Match match = Regex.Match(key, "^(.*)_(\\d+)$");
			if (match != null)
			{
				if (!match.Success)
				{
					goto IL_02f6;
				}
				string groups = (string)(object)match.Groups;
				if (groups != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18149E770");
					Capture capture = default;
					if (capture != null)
					{
						string value2 = capture.Value;
						string groups2 = (string)(object)match.Groups;
						if (groups2 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18149E770");
							Capture capture2 = default;
							if (capture2 != null)
							{
								string value3 = capture2.Value;
								if (faceByName != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
									Dictionary<object, object>.Enumerator enumerator = default;
									string text2 = default;
									Capture capture3 = default;
									while (enumerator.MoveNext())
									{
										string text = Regex.Escape(value2);
										string pattern = "^" + text + "_(\\d+)$";
										Match match2 = Regex.Match(text2, pattern);
										if (match2 != null)
										{
											if (match2.Success)
											{
												Capture groups3 = (Capture)(object)match2.Groups;
												if (groups3 == null)
												{
													throw new NullReferenceException();
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18149E770");
												if (capture3 == null)
												{
													throw new NullReferenceException();
												}
												string value4 = capture3.Value;
												if (value4 == null)
												{
													throw new NullReferenceException();
												}
												if (value4.Contains(value3))
												{
													((Dictionary<string, string>.Enumerator*)(&enumerator))->Dispose();
													Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
													return text2;
												}
											}
											continue;
										}
										throw new NullReferenceException();
									}
									((Dictionary<string, string>.Enumerator*)(&enumerator))->Dispose();
									if (faceByName != null)
									{
										if (((Dictionary<object, object>)(object)faceByName).TryGetValue((object)value2, out object value5))
										{
											return (string)value5;
										}
										goto IL_02f6;
									}
								}
							}
						}
					}
				}
			}
		}
		throw new NullReferenceException();
		IL_02f6:
		return null;
	}

	public VoiceReferenceReel()
	{
		//IL_0064: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AB0]");
		unreadColor = (Color)0;
		holdAfterSpoken = 0.6f;
		phrasePause = 0.3f;
		karaokeSecondsPerChar = 0.13f;
		Dictionary<string, string> dictionary = new Dictionary<string, string>();
		faceByName = dictionary;
	}

	unsafe static VoiceReferenceReel()
	{
		//IL_0008: Expected VT, but got Ref
		//IL_04ae: Expected VT, but got Ref
		//IL_052e: Expected native int or pointer, but got VT
		//IL_0558: Expected VT, but got Ref
		//IL_05b2: Expected native int or pointer, but got VT
		//IL_05dc: Expected VT, but got Ref
		//IL_0682: Expected native int or pointer, but got VT
		//IL_06ac: Expected VT, but got Ref
		//IL_072c: Expected native int or pointer, but got VT
		//IL_0756: Expected VT, but got Ref
		//IL_07d6: Expected native int or pointer, but got VT
		//IL_0800: Expected VT, but got Ref
		//IL_0893: Expected native int or pointer, but got VT
		//IL_08bd: Expected VT, but got Ref
		//IL_0917: Expected native int or pointer, but got VT
		//IL_0941: Expected VT, but got Ref
		//IL_099b: Expected native int or pointer, but got VT
		//IL_09c0: Expected VT, but got I4
		//IL_0a36: Expected VT, but got Ref
		//IL_0a7d: Expected native int or pointer, but got VT
		//IL_0aa7: Expected VT, but got Ref
		//IL_0b01: Expected native int or pointer, but got VT
		//IL_0b2b: Expected VT, but got Ref
		//IL_0b72: Expected native int or pointer, but got VT
		//IL_0bb8: Expected VT, but got Ref
		//IL_0bff: Expected native int or pointer, but got VT
		//IL_0c29: Expected VT, but got Ref
		//IL_0c70: Expected native int or pointer, but got VT
		//IL_0c9a: Expected VT, but got Ref
		//IL_0ce1: Expected native int or pointer, but got VT
		//IL_0d0b: Expected VT, but got Ref
		//IL_0d52: Expected native int or pointer, but got VT
		//IL_0d7c: Expected VT, but got Ref
		//IL_0dc3: Expected native int or pointer, but got VT
		//IL_0ded: Expected VT, but got Ref
		//IL_0e6d: Expected native int or pointer, but got VT
		//IL_0e97: Expected VT, but got Ref
		//IL_0ef1: Expected native int or pointer, but got VT
		//IL_0f1b: Expected VT, but got Ref
		//IL_0f75: Expected native int or pointer, but got VT
		//IL_0f9f: Expected VT, but got Ref
		//IL_0ff9: Expected native int or pointer, but got VT
		//IL_1023: Expected VT, but got Ref
		//IL_107d: Expected native int or pointer, but got VT
		//IL_10a7: Expected VT, but got Ref
		//IL_10ee: Expected native int or pointer, but got VT
		//IL_1118: Expected VT, but got Ref
		//IL_1172: Expected native int or pointer, but got VT
		//IL_119c: Expected VT, but got Ref
		//IL_11f6: Expected native int or pointer, but got VT
		//IL_1745: Expected F4, but got I4
		//IL_17b5: Expected F4, but got I4
		//IL_17c8: Expected F4, but got I4
		//IL_186b: Expected F4, but got I4
		//IL_18a3: Expected F4, but got I4
		//IL_1917: Expected F4, but got I8
		//IL_194f: Expected F4, but got I4
		//IL_1987: Expected F4, but got I4
		//IL_19bf: Expected F4, but got I4
		//IL_19f7: Expected F4, but got I4
		//IL_1a0a: Expected F4, but got I4
		//IL_1a42: Expected F4, but got I4
		//IL_1a55: Expected F4, but got I4
		//IL_1a8d: Expected F4, but got I4
		//IL_1aa4: Expected F4, but got I8
		//IL_1adc: Expected F4, but got I4
		(int, string[]) tuple2 = default;
		(int, string[]) tuple = ((int, string[]))(&tuple2);
		GroupNames = new string[19]
		{
			"", "呼びかけ", "お願い・注文", "得意げ・褒め", "催促・イライラ", "「バカ」と拗ねる", "イライラ・ため息", "しぶしぶ納得", "戸惑い", "呆れ",
			"ビクッ・しょんぼり", "痛み", "眠気・寝ぼけ", "嫌悪", "変態！", "怒鳴り", "真顔（冷たく）", "拒否・警告", "恥じらい"
		};
		(int, string[])[] groups = new (int, string[])[18];
		(int, string[]) tuple3 = (1, new string[6] { "request_pose_ask_1to2_1", "request_pose_ask_2to3_1", "request_pose_nag_again_1", "idle_1st_1", "idle_2nd_1", "idle_3rd_1" });
		_ = 0;
		(int, string[]) tuple4 = (2, new string[3] { "arin_request_first_1", "arin_request_resume_auto_1", "request_pose_obey_1" });
		_ = 0;
		(int, string[]) tuple5 = (3, new string[3] { "arin_request_obey_1", "arin_request_obey_2", "arin_request_obey_3" });
		_ = 0;
		(int, string[]) tuple6 = (4, new string[4] { "arin_request_ignore_1", "request_pose_ask_1to2_1_2", "request_cut_2_low_1_2", "request_cut_3_low_1_2" });
		_ = 0;
		(int, string[]) tuple7 = (5, new string[3] { "arin_request_ignore_again_1", "arin_request_ignore_again_2", "request_resume_pose_1" });
		_ = 0;
		(int, string[]) tuple8 = (6, new string[6] { "request_pose_nag_first_1", "request_cut_3_high_1", "idle_4th_1", "towel_skip_reply_1", "rage_weak_3", "undress_wear_6_arin" });
		_ = 0;
		(int, string[]) tuple9 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 128));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple9, (7, new string[5] { "request_ownway_reply_1_2", "towel_offer_reply_first_1", "towel_offer_reply_1", "undress_intro_first_arin", "undress_early_beg_success" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)-80]");
		_ = 0;
		(int, string[]) tuple10 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 112));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple10, (8, new string[3] { "request_ownway_reply_1", "towel_skip_arin_1", "undress_huh" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)-70]");
		_ = 0;
		(int, string[]) tuple11 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 96));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple11, (9, new string[7] { "request_cut_2_low_1", "request_cut_3_low_1", "request_pose_change_1", "rage_strong_low_1", "undress_stop_bra_seen", "arin_request_ownway_1", "undress_stop_bra_new" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)-60]");
		_ = 0;
		(int, string[]) tuple12 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 80));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple12, (10, new string[5] { "request_cut_1_low_1", "request_cut_1_high_1", "request_cut_2_high_1", "rage_strong_high_1", "rage_strong_high_3" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)-50]");
		_ = 0;
		(int, string[]) tuple13 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 64));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple13, (11, new string[5] { "pain_line_1", "pain_line_2", "pain_line_3", "pain_line_4", "pain_line_5" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)-40]");
		_ = 0;
		(int, string[]) tuple14 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 48));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple14, (12, new string[6] { "arin_request_doze_1", "pose_change_reply_dozing_1", "wake_1_arin_1", "wake_2_arin_3", "wake_3_arin_1", "wake_3_arin_2" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)-30]");
		_ = 0;
		(int, string[]) tuple15 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 32));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple15, (13, new string[3] { "wake_2_arin_2", "rage_angry_3_2", "wake_2_arin_1" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)-20]");
		_ = 0;
		(int, string[]) tuple16 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref tuple2, 16));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple16, (14, new string[3] { "rage_angry_2", "self_caught_2", "undress_wear_2_arin" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)-10]");
		_ = 0;
		tuple = ((int, string[]))0;
		tuple2 = (15, new string[3] { "rage_angry_1", "rage_angry_1_2", "undress_stop_panty" });
		(int, string[]) tuple17 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 16));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple17, (16, new string[2] { "rage_angry_3", "self_caught_1" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+10]");
		_ = 0;
		(int, string[]) tuple18 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 32));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple18, (17, new string[3] { "rage_strong_low_3", "rage_weak_1", "undress_early_beg_fail" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+20]");
		_ = 0;
		(int, string[]) tuple19 = ((int, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 48));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple19, (18, new string[2] { "undress_stop_bra_new_2", "undress_early_beg_success_2" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+30]");
		_ = 0;
		Groups = groups;
		(string, string[])[] fullVoice = new (string, string[])[13];
		(string, string[]) tuple20 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 64));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple20, ("入店のあいさつ・好感度Lv1（2回目まで）", new string[2] { "arin_greet_low_1", "arin_greet_low_1_2" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+40]");
		_ = 0;
		(string, string[]) tuple21 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 80));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple21, ("入店のあいさつ・好感度Lv1（3回目から）", new string[2] { "arin_greet_low_return_1_player", "arin_greet_low_return_1" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+50]");
		_ = 0;
		(string, string[]) tuple22 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 96));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple22, ("入店のあいさつ・好感度Lv2 ①", new string[2] { "arin_greet_lv2_1_player", "arin_greet_lv2_1" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+60]");
		_ = 0;
		(string, string[]) tuple23 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 112));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple23, ("入店のあいさつ・好感度Lv2 ②", new string[2] { "arin_greet_lv2_2_player", "arin_greet_lv2_2" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+70]");
		_ = 0;
		(string, string[]) tuple24 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 128));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple24, ("入店のあいさつ・前回怒って帰った後", new string[2] { "arin_greet_f_1_player", "arin_greet_f_1" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+80]");
		_ = 0;
		(string, string[]) tuple25 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 144));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple25, ("マッサージ終了・満足（好感度Lv1）", new string[5] { "end_good_lv1_1_arin", "end_good_lv1_2_arin", "end_good_lv1_3_arin", "end_good_lv1_4_arin", "end_good_lv1_5_arin" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+90]");
		_ = 0;
		(string, string[]) tuple26 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 160));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple26, ("マッサージ終了・満足（好感度Lv2）", new string[3] { "end_good_lv2_1_arin", "end_good_lv2_2_arin", "end_good_lv2_3_arin" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+A0]");
		_ = 0;
		(string, string[]) tuple27 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 176));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple27, ("マッサージ終了・普通（好感度Lv1）", new string[3] { "end_normal_lv1_1_arin", "end_normal_lv1_2_arin", "end_normal_lv1_3_arin" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+B0]");
		_ = 0;
		(string, string[]) tuple28 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 192));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple28, ("マッサージ終了・普通（好感度Lv2）", new string[3] { "end_normal_lv2_1_arin", "end_normal_lv2_2_arin", "end_normal_lv2_3_arin" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+C0]");
		_ = 0;
		(string, string[]) tuple29 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 208));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple29, ("マッサージ終了・不満", new string[3] { "end_bad_1_arin", "end_bad_2_player", "end_bad_3_arin" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+D0]");
		_ = 0;
		(string, string[]) tuple30 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 224));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple30, ("マッサージ終了・途中で終わらせた", new string[2] { "end_early_1_arin", "end_early_2_arin" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+E0]");
		_ = 0;
		(string, string[]) tuple31 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 240));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple31, ("激怒ゲームオーバー（1〜2回目）", new string[3] { "end_rage_low_1", "end_rage_again_1", "end_rage_follow" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+F0]");
		_ = 0;
		(string, string[]) tuple32 = ((string, string[]))System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref tuple2, 256));
		_ = 0;
		System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)tuple32, ("激怒ゲームオーバー（3回目）", new string[3] { "end_rage_low_1", "end_rage_last_1", "end_rage_follow" }));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1 (System.ValueTuple`2<System.Int32, System.String[]>)+100]");
		_ = 0;
		FullVoice = fullVoice;
		PhraseBreaks = new Dictionary<string, string[]>
		{
			{
				(object)"arin_greet_low_1_2",
				(object)new string[1] { "あ、言いすぎ" }
			},
			{
				(object)"arin_greet_low_return_1",
				(object)new string[5] { "あ、これは", "コホン", "とにかく", "よろしく", "はぁ" }
			},
			{
				(object)"arin_greet_lv2_1",
				(object)new string[2] { "マネージャーが", "気に入らなかったら" }
			},
			{
				(object)"arin_greet_lv2_2",
				(object)new string[4] { "また来ちゃい", "他に", "うぅっ", "それじゃあ" }
			},
			{
				(object)"arin_greet_f_1",
				(object)new string[3] { "はぁ～", "今回も", "わかりました？" }
			},
			{
				(object)"end_good_lv1_3_arin",
				(object)new string[1] { "その" }
			},
			{
				(object)"end_good_lv2_1_arin",
				(object)new string[1] { "おかげで" }
			},
			{
				(object)"end_good_lv2_2_arin",
				(object)new string[4] { "え？", "いえ", "マッサージの", "ブサイク" }
			},
			{
				(object)"end_normal_lv1_1_arin",
				(object)new string[1] { "普通" }
			},
			{
				(object)"end_normal_lv1_3_arin",
				(object)new string[1] { "お疲れ" }
			},
			{
				(object)"end_normal_lv2_1_arin",
				(object)new string[1] { "疲れも" }
			},
			{
				(object)"end_early_1_arin",
				(object)new string[1] { "まだ" }
			},
			{
				(object)"end_early_2_arin",
				(object)new string[2] { "何なの", "呆れる" }
			},
			{
				(object)"end_rage_low_1",
				(object)new string[2] { "クズ", "何度も" }
			},
			{
				(object)"end_rage_again_1",
				(object)new string[2] { "初めて", "ほんと無理" }
			},
			{
				(object)"end_rage_last_1",
				(object)new string[1] { "警察" }
			}
		};
		PhraseStarts = new Dictionary<string, float[]>
		{
			{
				(object)"arin_greet_low_1_2",
				(object)new float[2] { 0f, 1.0765521E+09f }
			},
			{
				(object)"arin_greet_low_return_1",
				(object)new float[6] { 2f, 4f, 6f, 8f, 10f, 12f }
			},
			{
				(object)"arin_greet_lv2_1",
				(object)new float[3] { 0f, 1.0737418E+09f, 1.0821304E+09f }
			},
			{
				(object)"arin_greet_lv2_2",
				(object)new float[5] { 0f, 2f, 4f, 6f, 8f }
			},
			{
				(object)"arin_greet_f_1",
				(object)new float[4] { 0f, 2f, 4f, 6f }
			},
			{
				(object)"end_good_lv1_3_arin",
				(object)new float[2] { 0f, 1.0681215E+09f }
			},
			{
				(object)"end_good_lv2_1_arin",
				(object)new float[2] { 0f, 1.0681215E+09f }
			},
			{
				(object)"end_good_lv2_2_arin",
				(object)new float[5] { 0f, 0.67f, 1.33f, 2.67f, -1f }
			},
			{
				(object)"end_normal_lv1_1_arin",
				(object)new float[2] { 0f, 3.2128369E+09f }
			},
			{
				(object)"end_normal_lv1_3_arin",
				(object)new float[2] { 0f, 1.0598167E+09f }
			},
			{
				(object)"end_normal_lv2_1_arin",
				(object)new float[2] { 0f, 1.0598167E+09f }
			},
			{
				(object)"end_early_1_arin",
				(object)new float[2] { 0f, 1.0598167E+09f }
			},
			{
				(object)"end_early_2_arin",
				(object)new float[3] { 0f, 1.0598167E+09f, 1.0681215E+09f }
			},
			{
				(object)"end_rage_low_1",
				(object)new float[3] { 0f, 1.0598167E+09f, 1.0681215E+09f }
			},
			{
				(object)"end_rage_again_1",
				(object)new float[3] { 0f, 1.0681215E+09f, 3.2128369E+09f }
			},
			{
				(object)"end_rage_last_1",
				(object)new float[2] { 0f, 1.0598167E+09f }
			}
		};
	}
}
