using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Text;
using System.Threading;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

public class DialogueManager : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CAutoNextAfterSkip_003Ed__47 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public DialogueManager _003C_003E4__this;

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
		public _003CAutoNextAfterSkip_003Ed__47(int _003C_003E1__state)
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
			//IL_0097: Expected I4, but got I8
			//IL_0145: Expected I4, but got Obj
			DialogueManager dialogueManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					WaitForSeconds waitForSeconds = new WaitForSeconds(dialogueManager.autoNextDelay);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0120;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					List<Dialogue> dialogues = dialogueManager.dialogues;
					if (dialogueManager.dialogues != null)
					{
						if (dialogueManager.count >= dialogues._size)
						{
							_003C_003E4__this.OnOff(_flag: false);
							goto IL_0120;
						}
						_003C_003E4__this.NextDialogue();
						return false;
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0120:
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
	private sealed class _003CTypeDialogue_003Ed__46 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public DialogueManager _003C_003E4__this;

		public float hold;

		public int line;

		public string dialogue;

		private DialogueMarkup.Line _003Cmarkup_003E5__2;

		private int _003Ccut_003E5__3;

		private int _003Cshown_003E5__4;

		private int _003Cvisible_003E5__5;

		private Image[] _003Cboxes_003E5__6;

		private bool[] _003CwasOn_003E5__7;

		private List<DialogueMarkup.Item>.Enumerator _003C_003E7__wrap7;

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
		public _003CTypeDialogue_003Ed__46(int _003C_003E1__state)
		{
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		unsafe void IDisposable.Dispose()
		{
			//IL_0065: Unknown result type (might be due to invalid IL or missing references)
			//IL_006a: Expected VT, but got Unknown
			//IL_0073: Expected Ref, but got VT
			//IL_002f: Expected Obj, but got I4
			if (_003C_003E1__state != -3)
			{
				object obj = _003C_003E1__state + -2;
				if ((nint)obj > 1)
				{
					return;
				}
			}
			_ = 4294967295L;
			object obj2 = default;
			List<DialogueMarkup.Item>.Enumerator enumerator = (List<DialogueMarkup.Item>.Enumerator)(obj2 + 96);
			((List<DialogueMarkup.Item>.Enumerator*)enumerator)->Dispose();
		}

		private unsafe bool MoveNext()
		{
			//IL_1694: Expected Obj, but got I
			//IL_0477: Expected I4, but got Obj
			//IL_001b: Expected Obj, but got I
			//IL_04ca: Expected I4, but got Obj
			//IL_014e: Expected I4, but got Obj
			//IL_0032: Unknown result type (might be due to invalid IL or missing references)
			//IL_0037: Expected Obj, but got Unknown
			//IL_04e0: Expected I, but got Obj
			//IL_051e: Invalid comparison between VT and I4
			//IL_16da: Unknown result type (might be due to invalid IL or missing references)
			//IL_16df: Expected VT, but got Unknown
			//IL_16e8: Expected Ref, but got VT
			//IL_004e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0053: Expected I4, but got Unknown
			//IL_1652: Expected Obj, but got VT
			//IL_056c: Expected Obj, but got I
			//IL_0592: Expected I, but got Obj
			//IL_17d0: Expected I, but got I8
			//IL_17d9: Unknown result type (might be due to invalid IL or missing references)
			//IL_17de: Expected VT, but got Unknown
			//IL_17e7: Expected Ref, but got VT
			//IL_05e2: Expected I, but got Obj
			//IL_13e2: Expected Obj, but got I4
			//IL_0d70: Expected I, but got Obj
			//IL_01b9: Expected Obj, but got I
			//IL_16c6: Expected I4, but got Obj
			//IL_0e1d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e22: Expected Obj, but got Unknown
			//IL_0e43: Expected I4, but got Obj
			//IL_06a1: Expected I, but got Obj
			//IL_01ef: Expected Obj, but got I
			//IL_089f: Expected Obj, but got I
			//IL_0e59: Expected I, but got Obj
			//IL_0644: Expected Obj, but got VT
			//IL_0652: Expected I, but got Obj
			//IL_03b9: Expected I, but got Obj
			//IL_0bc8: Expected Obj, but got I
			//IL_0a37: Expected Obj, but got I4
			//IL_011f: Expected Obj, but got I
			//IL_0f1e: Expected I4, but got Obj
			//IL_0109: Expected Obj, but got I
			//IL_03f6: Expected I, but got Obj
			//IL_0a57: Expected Obj, but got I4
			//IL_0a77: Expected I4, but got Obj
			//IL_0a7c: Expected I, but got Obj
			//IL_0a89: Expected Obj, but got I4
			//IL_0f34: Expected I, but got Obj
			//IL_06e3: Expected Obj, but got I
			//IL_06f4: Expected I4, but got Obj
			//IL_091b: Expected Obj, but got I4
			//IL_072e: Expected I, but got Obj
			//IL_0fea: Expected I4, but got Obj
			//IL_0ff8: Expected I4, but got Obj
			//IL_0441: Expected VT, but got Obj
			//IL_02e3: Expected I, but got Obj
			//IL_077a: Expected Obj, but got VT
			//IL_077f: Expected I, but got Obj
			//IL_174a: Unknown result type (might be due to invalid IL or missing references)
			//IL_174f: Expected Obj, but got Unknown
			//IL_1787: Expected Obj, but got I4
			//IL_178f: Unknown result type (might be due to invalid IL or missing references)
			//IL_1794: Expected Obj, but got Unknown
			//IL_09a2: Expected Obj, but got I
			//IL_103e: Expected I4, but got Obj
			//IL_14d6: Expected VT, but got Obj
			//IL_098c: Expected Obj, but got I
			//IL_07c4: Expected Obj, but got VT
			//IL_07c9: Expected I, but got Obj
			//IL_081a: Expected I, but got I8
			//IL_1336: Expected I, but got Obj
			//IL_10de: Expected Obj, but got I
			//IL_1378: Expected I, but got Obj
			//IL_13a2: Expected F4, but got VT
			//IL_1237: Expected Obj, but got I
			//IL_1290: Expected I, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
			DialogueManager dialogueManager = (DialogueManager)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+10]");
			bool flag = (nint)0 == 0;
			Text text = default;
			Color color;
			int num10;
			nint num6;
			Canvas canvas;
			Text text2;
			if (!flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+10]");
				object obj = -1;
				bool flag2;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						int num = obj2 - 1;
						if (!flag)
						{
							if (num != 1)
							{
								return false;
							}
							_ = 4294967295L;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
							if ((nint)0 != 0)
							{
								List<Dialogue> dialogues = dialogueManager.dialogues;
								if (dialogueManager.count >= dialogues._size)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
									((DialogueManager)0).OnOff(_flag: false);
								}
								else
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
									((DialogueManager)0).NextDialogue();
								}
								goto IL_0c99;
							}
							flag2 = (byte)(int)text != 0;
							throw new NullReferenceException();
						}
					}
					_ = 4294967293L;
					goto IL_16d1;
				}
				_ = 4294967295L;
				int num2 = 0;
				flag2 = (byte)(int)text != 0;
				Component component;
				while (true)
				{
					RectTransform rectTransform = ((Graphic)text).m_RectTransform;
					bool flag3 = (object)((Graphic)text).m_RectTransform == null;
					text2 = text;
					if (!flag3)
					{
						int num3 = num2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v223 (UnityEngine.RectTransform)+18]");
						if ((nint)num3 >= (nint)0)
						{
							break;
						}
						int num4 = num2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v223 (UnityEngine.RectTransform)+18]");
						bool flag4 = (nint)num4 >= (nint)0;
						int num = num2;
						if (!flag4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v223 (UnityEngine.RectTransform)+20+v142 @ rsi_v62 (System.Int32)*8]");
							component = (Component)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v223 (UnityEngine.RectTransform)+20+v142 @ rsi_v62 (System.Int32)*8]");
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v223 (UnityEngine.RectTransform)+20+v142 @ rsi_v62 (System.Int32)*8]");
								GameObject gameObject = ((Component)0).gameObject;
								component = ((Graphic)text).m_CanvasRenderer;
								bool flag5 = (object)((Graphic)text).m_CanvasRenderer == null;
								GameObject gameObject2 = gameObject;
								flag2 = false;
								if (!flag5)
								{
									int num5 = num2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1034 @ rcx_v141 (UnityEngine.Component)+18]");
									bool flag6 = (nint)num5 >= (nint)0;
									gameObject2 = gameObject;
									flag2 = false;
									if (!flag6)
									{
										bool flag7 = (object)gameObject == null;
										gameObject2 = gameObject;
										flag2 = false;
										if (!flag7)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rsi_v62 (System.Int32)+20+v1034 @ rcx_v141 (UnityEngine.Component)]");
											bool flag8 = (nint)0 == 0;
											flag2 = !flag8;
											gameObject.SetActive(flag2);
											num2++;
											gameObject2 = gameObject;
											num6 = unchecked((nint)null);
											continue;
										}
										throw new NullReferenceException();
									}
									throw new IndexOutOfRangeException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						component = (Component)num;
						throw new IndexOutOfRangeException();
					}
					throw new NullReferenceException();
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
				bool flag9 = (nint)0 == 0;
				text2 = text;
				if (flag9)
				{
					throw new NullReferenceException();
				}
				component = dialogueManager.NameText;
				if ((object)dialogueManager.NameText == null)
				{
					text2 = (Text)component;
					throw new NullReferenceException();
				}
				GameObject gameObject3 = dialogueManager.NameText.gameObject;
				bool flag10 = (object)gameObject3 == null;
				flag2 = false;
				if (flag10)
				{
					throw new NullReferenceException();
				}
				gameObject3.SetActive(value: true);
				component = dialogueManager.DialogueText;
				bool flag11 = (object)dialogueManager.DialogueText == null;
				flag2 = true;
				num6 = unchecked((nint)null);
				if (flag11)
				{
					throw new NullReferenceException();
				}
				GameObject gameObject4 = dialogueManager.DialogueText.gameObject;
				bool flag12 = (object)gameObject4 == null;
				flag2 = false;
				num6 = unchecked((nint)null);
				if (flag12)
				{
					throw new NullReferenceException();
				}
				gameObject4.SetActive(value: true);
				dialogueManager.isHolding = false;
				((Graphic)text).m_RectTransform = null;
				((Graphic)text).m_CanvasRenderer = null;
				UnityAction unityAction = default;
				color = (Color)unityAction;
				Text text3 = text;
			}
			else
			{
				_ = 4294967295L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
				bool flag13 = (nint)0 == 0;
				bool flag14 = (byte)(int)text != 0;
				if (flag13)
				{
					throw new NullReferenceException();
				}
				dialogueManager.isTyping = true;
				dialogueManager.typedMarks = 0;
				Text dialogueText = dialogueManager.DialogueText;
				bool flag15 = (object)dialogueManager.DialogueText == null;
				flag14 = (byte)(int)text != 0;
				if (flag15)
				{
					throw new NullReferenceException();
				}
				nint num7 = (nint)dialogueText;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v186 @ r8_v59 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				num6 = 0;
				dialogueManager.DialogueText.text = "";
				color = ((Graphic)text).m_Color;
				bool flag16 = ((Graphic)text).m_Color > (object)0;
				canvas = null;
				Text text3 = text;
				if (flag16)
				{
					dialogueManager.isHolding = true;
					Image[] array = new Image[3];
					bool flag17 = array == null;
					canvas = null;
					flag14 = true;
					if (!flag17)
					{
						bool flag18 = (object)dialogueManager.DialogueBox_Normal == null;
						int num8 = 3;
						Text typeFromHandle = (Text)(object)typeof(Image[]);
						if (!flag18)
						{
							nint num9 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1131 @ rdx_v111 (Il2CppClass<UnityEngine.RectTransform>)+40]");
							num8 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj3 = default;
							bool flag19 = obj3 == null;
							typeFromHandle = (Text)(object)dialogueManager.DialogueBox_Normal;
							canvas = null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1131 @ rdx_v111 (Il2CppClass<UnityEngine.RectTransform>)+40]");
							num10 = 0;
							text2 = (Text)(object)dialogueManager.DialogueBox_Normal;
							if (flag19)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								num8 = 0;
								Text text4 = default;
								typeFromHandle = text4;
								throw text4;
							}
						}
						bool flag20 = array.Length <= 0;
						canvas = null;
						if (!flag20)
						{
							array[0] = dialogueManager.DialogueBox_Normal;
							Text text5 = (Text)(array + 32);
							bool flag21 = (object)dialogueManager.DialogueBox_Arin == null;
							int num11 = (int)dialogueManager.DialogueBox_Normal;
							if (!flag21)
							{
								nint num12 = (nint)array;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1687 @ rdx_v109 (Il2CppClass<UnityEngine.RectTransform>)+40]");
								num11 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj4 = default;
								bool flag22 = obj4 == null;
								text5 = (Text)(object)dialogueManager.DialogueBox_Arin;
								canvas = null;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1687 @ rdx_v109 (Il2CppClass<UnityEngine.RectTransform>)+40]");
								num8 = 0;
								typeFromHandle = (Text)(object)dialogueManager.DialogueBox_Arin;
								if (flag22)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									num11 = 0;
									Text text6 = default;
									text5 = text6;
									throw text6;
								}
							}
							bool flag23 = array.Length <= 1;
							canvas = null;
							if (!flag23)
							{
								array[1] = dialogueManager.DialogueBox_Arin;
								bool flag24 = (object)dialogueManager.DialogueBox_Narration == null;
								int num13 = (int)dialogueManager.DialogueBox_Arin;
								if (!flag24)
								{
									nint num14 = (nint)array;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1946 @ rdx_v107 (Il2CppClass<UnityEngine.RectTransform>)+40]");
									num13 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
									object obj5 = default;
									bool flag25 = obj5 == null;
									canvas = null;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1946 @ rdx_v107 (Il2CppClass<UnityEngine.RectTransform>)+40]");
									num11 = 0;
									text5 = (Text)(object)dialogueManager.DialogueBox_Narration;
									if (flag25)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
										num13 = 0;
										object obj6 = default;
										throw obj6;
									}
								}
								bool flag26 = array.Length <= 2;
								canvas = null;
								if (!flag26)
								{
									array[2] = dialogueManager.DialogueBox_Narration;
									((Graphic)text).m_RectTransform = (RectTransform)(object)array;
									flag14 = (byte)(int)((Graphic)text).m_RectTransform != 0;
									bool flag27 = (byte)(int)(~((Graphic)text).m_RectTransform) != 0;
									canvas = null;
									if (!flag27)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rdx_v29 (System.Boolean)+18]");
										bool[] array2 = (bool[])(object)(((Graphic)text).m_CanvasRenderer = (CanvasRenderer)(object)new bool[0]);
										int num15 = 0;
										num13 = (int)array2;
										while (true)
										{
											RectTransform rectTransform2 = ((Graphic)text).m_RectTransform;
											bool flag28 = (object)((Graphic)text).m_RectTransform == null;
											canvas = null;
											flag14 = (byte)num13 != 0;
											if (flag28)
											{
												break;
											}
											int num16 = num15;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2094 @ rcx_v119 (UnityEngine.RectTransform)+18]");
											if ((nint)num16 < (nint)0)
											{
												CanvasRenderer canvasRenderer = ((Graphic)text).m_CanvasRenderer;
												int num17 = num15;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2094 @ rcx_v119 (UnityEngine.RectTransform)+18]");
												bool flag29 = (nint)num17 >= (nint)0;
												canvas = null;
												if (!flag29)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2094 @ rcx_v119 (UnityEngine.RectTransform)+20+v519 @ rdi_v42 (System.Int32)*8]");
													bool flag30 = (nint)0 == 0;
													canvas = null;
													if (!flag30)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2094 @ rcx_v119 (UnityEngine.RectTransform)+20+v519 @ rdi_v42 (System.Int32)*8]");
														GameObject gameObject5 = ((Component)0).gameObject;
														bool flag31 = (object)gameObject5 == null;
														canvas = null;
														num13 = 0;
														if (!flag31)
														{
															bool activeSelf = gameObject5.activeSelf;
															bool flag32 = (object)((Graphic)text).m_CanvasRenderer == null;
															canvas = null;
															num13 = 0;
															if (!flag32)
															{
																bool flag33 = num15 >= (canvasRenderer.isMask ? 1 : 0);
																canvas = null;
																num13 = 0;
																if (!flag33)
																{
																	RectTransform rectTransform3 = ((Graphic)text).m_RectTransform;
																	bool flag34 = (object)((Graphic)text).m_RectTransform == null;
																	canvas = null;
																	num13 = 0;
																	if (!flag34)
																	{
																		int num18 = num15;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2221 @ rcx_v131 (UnityEngine.RectTransform)+18]");
																		bool flag35 = (nint)num18 >= (nint)0;
																		canvas = null;
																		num13 = 0;
																		if (!flag35)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2221 @ rcx_v131 (UnityEngine.RectTransform)+20+v519 @ rdi_v42 (System.Int32)*8]");
																			bool flag36 = (nint)0 == 0;
																			canvas = null;
																			num13 = 0;
																			if (!flag36)
																			{
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2221 @ rcx_v131 (UnityEngine.RectTransform)+20+v519 @ rdi_v42 (System.Int32)*8]");
																				GameObject gameObject6 = ((Component)0).gameObject;
																				bool flag37 = (object)gameObject6 == null;
																				canvas = null;
																				num13 = 0;
																				if (!flag37)
																				{
																					gameObject6.SetActive(value: false);
																					num15++;
																					num13 = 0;
																					num6 = unchecked((nint)null);
																					continue;
																				}
																				throw new NullReferenceException();
																			}
																			throw new NullReferenceException();
																		}
																		throw new IndexOutOfRangeException();
																	}
																	throw new NullReferenceException();
																}
																throw new IndexOutOfRangeException();
															}
															throw new NullReferenceException();
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												throw new IndexOutOfRangeException();
											}
											bool flag38 = (object)dialogueManager.NameText == null;
											canvas = null;
											flag14 = (byte)num13 != 0;
											if (!flag38)
											{
												GameObject gameObject7 = dialogueManager.NameText.gameObject;
												bool flag39 = (object)gameObject7 == null;
												canvas = null;
												flag14 = false;
												if (!flag39)
												{
													gameObject7.SetActive(value: false);
													bool flag40 = (object)dialogueManager.DialogueText == null;
													canvas = null;
													flag14 = false;
													num6 = unchecked((nint)null);
													if (!flag40)
													{
														GameObject gameObject8 = dialogueManager.DialogueText.gameObject;
														bool flag41 = (object)gameObject8 == null;
														canvas = null;
														num13 = 0;
														num6 = unchecked((nint)null);
														if (!flag41)
														{
															gameObject8.SetActive(value: false);
															WaitForSecondsRealtime cancellationTokenSource = new WaitForSecondsRealtime((float)((Graphic)text).m_Color);
															((MonoBehaviour)text).m_CancellationTokenSource = (CancellationTokenSource)(object)cancellationTokenSource;
															((UnityEngine.Object)text).m_CachedPtr = (IntPtr)1;
															return true;
														}
														flag14 = (byte)num13 != 0;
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
								throw new IndexOutOfRangeException();
							}
							throw new IndexOutOfRangeException();
						}
						throw new IndexOutOfRangeException();
					}
					UnityAction unityAction = (UnityAction)color;
					throw new NullReferenceException();
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v375 @ rdx_v71 (UnityEngine.UI.Text)+2C]");
			num10 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
			nint num19 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v375 @ rdx_v71 (UnityEngine.UI.Text)+2C]");
			((DialogueManager)num19).PlayLineVoice(0);
			text2 = dialogueManager.DialogueText;
			bool flag42 = (object)dialogueManager.DialogueText == null;
			num6 = unchecked((nint)null);
			nint num20;
			if (!flag42)
			{
				dialogueManager.DialogueText.supportRichText = true;
				text2 = dialogueManager.DialogueText;
				bool flag43 = (object)dialogueManager.DialogueText == null;
				num10 = 1;
				num6 = unchecked((nint)null);
				if (!flag43)
				{
					bool resizeTextForBestFit = dialogueManager.DialogueText.resizeTextForBestFit;
					text2 = dialogueManager.DialogueText;
					int baseSize;
					if (resizeTextForBestFit)
					{
						bool flag44 = (object)dialogueManager.DialogueText == null;
						UnityAction unityAction = (UnityAction)color;
						bool flag2 = false;
						num6 = unchecked((nint)null);
						if (flag44)
						{
							throw new NullReferenceException();
						}
						int resizeTextMaxSize = dialogueManager.DialogueText.resizeTextMaxSize;
						baseSize = resizeTextMaxSize;
					}
					else
					{
						bool flag45 = (object)dialogueManager.DialogueText == null;
						num10 = 0;
						num6 = unchecked((nint)null);
						if (flag45)
						{
							throw new NullReferenceException();
						}
						int fontSize = dialogueManager.DialogueText.fontSize;
						baseSize = fontSize;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+30]");
					DialogueMarkup.Line line = DialogueMarkup.Parse((string)0, baseSize);
					((Graphic)text).m_SkipLayoutUpdate = (byte)(int)line != 0;
					num10 = CutCharsLeft;
					_ = CutCharsLeft;
					_ = 0;
					bool skipLayoutUpdate = ((Graphic)text).m_SkipLayoutUpdate;
					bool flag46 = (byte)(~(((Graphic)text).m_SkipLayoutUpdate ? 1u : 0u)) != 0;
					num6 = unchecked((nint)null);
					text2 = text;
					if (!flag46)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1836 @ rax_v152 (System.Boolean)+18]");
						_ = 0;
						num20 = (((Graphic)text).m_SkipLayoutUpdate ? 1 : 0);
						bool flag47 = !((Graphic)text).m_SkipLayoutUpdate;
						UnityAction unityAction = (UnityAction)color;
						num6 = unchecked((nint)null);
						text2 = text;
						if (!flag47)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1729 @ rdx_v60 (Il2CppMethodInfo)+10]");
							num20 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1729 @ rdx_v60 (Il2CppMethodInfo)+10]");
							bool flag48 = (nint)0 == 0;
							unityAction = (UnityAction)color;
							num6 = unchecked((nint)null);
							text2 = text;
							if (!flag48)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
								Canvas canvas2 = default;
								((Graphic)text).m_Canvas = canvas2;
								UnityAction unityAction2 = default;
								((Graphic)text).m_OnDirtyLayoutCallback = unityAction2;
								((UnityEngine.Object)text).m_CachedPtr = unchecked((nint)4294967293L);
								canvas = canvas2;
								unityAction = unityAction2;
								num6 = 0;
								goto IL_16d1;
							}
							throw new NullReferenceException();
						}
						color = (Color)unityAction;
						num10 = (int)num20;
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			throw new NullReferenceException();
			IL_0c99:
			return false;
			IL_16d1:
			object obj9 = default;
			while (true)
			{
				List<DialogueMarkup.Item>.Enumerator enumerator = (List<DialogueMarkup.Item>.Enumerator)(text + 96);
				if (!((List<DialogueMarkup.Item>.Enumerator*)enumerator)->MoveNext())
				{
					break;
				}
				if (((Graphic)text).m_OnDirtyLayoutCallback == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+40]");
					if ((nint)0 > (nint)0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+48]");
						nint num21 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+40]");
						object obj7 = num21 - 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+44]");
						if (0 >= (nint)obj7)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
							bool flag49 = (nint)0 == 0;
							bool flag2 = false;
							text2 = text;
							if (!flag49)
							{
								dialogueManager.isTyping = false;
								CutCharsLeft = 0;
								text2 = (Text)dialogueManager.count;
								List<Dialogue> dialogues2 = dialogueManager.dialogues;
								bool flag50 = dialogueManager.dialogues == null;
								flag2 = false;
								if (!flag50)
								{
									if (dialogueManager.count >= dialogues2._size)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
										((DialogueManager)0).OnOff(_flag: false);
									}
									else
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
										((DialogueManager)0).NextDialogue();
									}
									((_003CTypeDialogue_003Ed__46)(object)text)._003C_003Em__Finally1();
									return false;
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+44]");
					int num22 = (int)((nint)0 + (nint)1);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
					bool flag51 = (nint)0 == 0;
					num20 = num22;
					text2 = text;
					if (!flag51)
					{
						bool flag52 = !((Graphic)text).m_SkipLayoutUpdate;
						num20 = num22;
						text2 = (Text)((Graphic)text).m_SkipLayoutUpdate;
						if (!flag52)
						{
							string text7 = ((DialogueMarkup.Line)((Graphic)text).m_SkipLayoutUpdate).Build(num22);
							bool flag53 = (object)dialogueManager.DialogueText == null;
							bool flag2 = (byte)(int)text7 != 0;
							num6 = unchecked((nint)null);
							text2 = (Text)((Graphic)text).m_SkipLayoutUpdate;
							if (!flag53)
							{
								dialogueManager.DialogueText.text = text7;
								float num23 = ((Input.GetKey(KeyCode.LeftControl) || Input.GetKey(KeyCode.RightControl)) ? (dialogueManager.charInterval * 0.05f) : dialogueManager.charInterval);
								object obj8 = obj9 & 0x10;
								bool flag54 = obj8 == null;
								bool flag55 = (nint)obj8 < 0;
								bool flag56 = !flag55;
								object obj10 = !flag56;
								object obj11 = obj10 | flag54;
								if (obj11 == null)
								{
									num23 *= 2.5f;
								}
								WaitForSeconds cancellationTokenSource2 = new WaitForSeconds(num23);
								((MonoBehaviour)text).m_CancellationTokenSource = (CancellationTokenSource)(object)cancellationTokenSource2;
								((UnityEngine.Object)text).m_CachedPtr = (IntPtr)3;
								return true;
							}
							num20 = (flag2 ? 1 : 0);
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
				bool flag57 = (nint)0 == 0;
				num20 = 0;
				text2 = text;
				if (!flag57)
				{
					num6 = dialogueManager.typedMarks + 1;
					dialogueManager.typedMarks = (int)num6;
					Action<int, int> pauseMarkReached = DialogueManager.m_PauseMarkReached;
					if (DialogueManager.m_PauseMarkReached != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1202 @ rcx_v23 (System.Action`2<System.Int32, System.Int32>)+28]");
						GameObject gameObject2 = (GameObject)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1202 @ rcx_v23 (System.Action`2<System.Int32, System.Int32>)+18] (should have been resolved before IL gen)");
					}
					if (!Input.GetKey(KeyCode.LeftControl) && !Input.GetKey(KeyCode.RightControl))
					{
						WaitForSeconds cancellationTokenSource3 = new WaitForSeconds(dialogueManager.pauseTime);
						((MonoBehaviour)text).m_CancellationTokenSource = (CancellationTokenSource)(object)cancellationTokenSource3;
						((UnityEngine.Object)text).m_CachedPtr = (IntPtr)2;
						return true;
					}
					continue;
				}
				throw new NullReferenceException();
			}
			((UnityEngine.Object)text).m_CachedPtr = unchecked((nint)4294967295L);
			List<DialogueMarkup.Item>.Enumerator enumerator2 = (List<DialogueMarkup.Item>.Enumerator)(text + 96);
			((List<DialogueMarkup.Item>.Enumerator*)enumerator2)->Dispose();
			((Graphic)text).m_Canvas = null;
			((Graphic)text).m_OnDirtyLayoutCallback = null;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v41 @ stack_8_v2 (UnityEngine.UI.Text)+20]");
			bool flag58 = (nint)0 == 0;
			canvas = null;
			num20 = 0;
			text2 = null;
			if (!flag58)
			{
				dialogueManager.isTyping = false;
				Action<int> lineTyped = DialogueManager.m_LineTyped;
				if (DialogueManager.m_LineTyped != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1513 @ rcx_v10 (System.Action`1<System.Int32>)+18] (should have been resolved before IL gen)");
				}
				if (!Input.GetKey(KeyCode.LeftControl) && !Input.GetKey(KeyCode.RightControl))
				{
					goto IL_0c99;
				}
				WaitForSeconds cancellationTokenSource4 = new WaitForSeconds(dialogueManager.autoNextDelay);
				((MonoBehaviour)text).m_CancellationTokenSource = (CancellationTokenSource)(object)cancellationTokenSource4;
				((UnityEngine.Object)text).m_CachedPtr = (IntPtr)4;
				return true;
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
			List<DialogueMarkup.Item>.Enumerator enumerator = (List<DialogueMarkup.Item>.Enumerator)(this + 96);
			((List<DialogueMarkup.Item>.Enumerator*)enumerator)->Dispose();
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
	private Image DialogueBox_Normal;

	[SerializeField]
	private Image DialogueBox_Arin;

	[SerializeField]
	private Image DialogueBox_Narration;

	[SerializeField]
	private Text NameText;

	[SerializeField]
	private Text DialogueText;

	[SerializeField]
	private GameObject dialogueBlocker;

	private bool isDialogue;

	private bool isTyping;

	private int count;

	private List<Dialogue> dialogues;

	[SerializeField]
	private float charInterval;

	[SerializeField]
	private float pauseTime;

	[SerializeField]
	private float autoNextDelay;

	private string[] languageColumnPrefixes;

	public Action<int> OnDialogueLineStart;

	public Action OnDialogueEnd;

	[CompilerGenerated]
	private static Action<string> m_SpeakerChanged;

	[CompilerGenerated]
	private static Action<int, int> m_PauseMarkReached;

	[CompilerGenerated]
	private static Action<int> m_LineTyped;

	private int typedMarks;

	public static int CutCharsLeft;

	public static float HoldSeconds;

	private bool isHolding;

	private string currentFile;

	private AudioSource voice;

	public bool IsOpen => isDialogue;

	private int BaseFontSize
	{
		get
		{
			//IL_00bb: Expected I4, but got Obj
			if ((object)DialogueText != null)
			{
				if (DialogueText.resizeTextForBestFit)
				{
					if ((object)DialogueText != null)
					{
						return DialogueText.resizeTextMaxSize;
					}
				}
				else if ((object)DialogueText != null)
				{
					return DialogueText.fontSize;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	public static event Action<string> SpeakerChanged
	{
		[CompilerGenerated]
		add
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0050: Expected I, but got Obj
			Delegate obj = DialogueManager.m_SpeakerChanged;
			object obj4 = default;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, value);
				if ((object)obj2 == null)
				{
					object obj3 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag = obj4 == null;
					object obj3 = obj4;
					if (flag)
					{
						break;
					}
				}
				nint num = (nint)typeof(DialogueManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj5 != obj;
				obj = obj5;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
		[CompilerGenerated]
		remove
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0050: Expected I, but got Obj
			Delegate obj = DialogueManager.m_SpeakerChanged;
			object obj4 = default;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				if ((object)obj2 == null)
				{
					object obj3 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag = obj4 == null;
					object obj3 = obj4;
					if (flag)
					{
						break;
					}
				}
				nint num = (nint)typeof(DialogueManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj5 != obj;
				obj = obj5;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
	}

	public static event Action<int, int> PauseMarkReached
	{
		[CompilerGenerated]
		add
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0050: Expected I, but got Obj
			//IL_0066: Expected Obj, but got I
			Delegate obj = DialogueManager.m_PauseMarkReached;
			object obj4 = default;
			Delegate obj6 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, value);
				if ((object)obj2 == null)
				{
					object obj3 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag = obj4 == null;
					object obj3 = obj4;
					if (flag)
					{
						break;
					}
				}
				nint num = (nint)typeof(DialogueManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v6 (Il2CppClass<DialogueManager>)+B8]");
				object obj5 = (nint)0 + (nint)8;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj6 != obj;
				obj = obj6;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
		[CompilerGenerated]
		remove
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0050: Expected I, but got Obj
			//IL_0066: Expected Obj, but got I
			Delegate obj = DialogueManager.m_PauseMarkReached;
			object obj4 = default;
			Delegate obj6 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				if ((object)obj2 == null)
				{
					object obj3 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag = obj4 == null;
					object obj3 = obj4;
					if (flag)
					{
						break;
					}
				}
				nint num = (nint)typeof(DialogueManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v6 (Il2CppClass<DialogueManager>)+B8]");
				object obj5 = (nint)0 + (nint)8;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj6 != obj;
				obj = obj6;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
	}

	public static event Action<int> LineTyped
	{
		[CompilerGenerated]
		add
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0050: Expected I, but got Obj
			//IL_0066: Expected Obj, but got I
			Delegate obj = DialogueManager.m_LineTyped;
			object obj4 = default;
			Delegate obj6 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, value);
				if ((object)obj2 == null)
				{
					object obj3 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag = obj4 == null;
					object obj3 = obj4;
					if (flag)
					{
						break;
					}
				}
				nint num = (nint)typeof(DialogueManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v6 (Il2CppClass<DialogueManager>)+B8]");
				object obj5 = (nint)0 + (nint)16;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj6 != obj;
				obj = obj6;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
		[CompilerGenerated]
		remove
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0050: Expected I, but got Obj
			//IL_0066: Expected Obj, but got I
			Delegate obj = DialogueManager.m_LineTyped;
			object obj4 = default;
			Delegate obj6 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				if ((object)obj2 == null)
				{
					object obj3 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag = obj4 == null;
					object obj3 = obj4;
					if (flag)
					{
						break;
					}
				}
				nint num = (nint)typeof(DialogueManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v6 (Il2CppClass<DialogueManager>)+B8]");
				object obj5 = (nint)0 + (nint)16;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj6 != obj;
				obj = obj6;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
	}

	private void PlayLineVoice(int line)
	{
		if (voice == null)
		{
			SoundManager soundManager = UnityEngine.Object.FindFirstObjectByType<SoundManager>();
			if (soundManager != null)
			{
				voice = soundManager.Voice;
			}
		}
		if (voice != null)
		{
			voice.Stop();
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			string path = $"Voice/Dialogue/{currentFile}/{arg}";
			AudioClip audioClip = Resources.Load<AudioClip>(path);
			if (audioClip != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
				voice.Play();
			}
		}
	}

	public void ShowDialogue(string fileName)
	{
		if (!isDialogue)
		{
			currentFile = fileName;
			string path = "Dialogue/" + fileName;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (textAsset == null)
			{
				string message = "Resources/Dialogue/" + fileName + ".csv not found!";
				Debug.LogError(message);
			}
			LoadDialogue(textAsset);
			OnOff(_flag: true);
			count = 0;
			NextDialogue();
		}
	}

	public void SetDialogueLine(int index, string text)
	{
		if (index >= 0)
		{
			List<Dialogue> list = dialogues;
			if (index < list._size)
			{
				Dialogue dialogue = list[index];
				dialogue.dialogue = text;
			}
		}
	}

	public void FormatDialogueLine(int index, params object[] args)
	{
		if (index >= 0)
		{
			List<Dialogue> list = dialogues;
			if (index < list._size)
			{
				Dialogue dialogue = list[index];
				Dialogue dialogue2 = dialogues[index];
				string dialogue3 = string.Format(dialogue2.dialogue, args);
				dialogue.dialogue = dialogue3;
			}
		}
	}

	public void SetDialogueEvents(Action<int> onLineStart)
	{
		OnDialogueLineStart = onLineStart;
	}

	public void SetDialogueEndEvent(Action onDialogueEnd)
	{
		OnDialogueEnd = onDialogueEnd;
	}

	private TextAsset GetLocalizedTextAsset(string fileName)
	{
		string path = "Dialogue/" + fileName;
		TextAsset textAsset = Resources.Load<TextAsset>(path);
		if (textAsset == null)
		{
			string message = "Resources/Dialogue/" + fileName + ".csv not found!";
			Debug.LogError(message);
		}
		return textAsset;
	}

	private void LoadDialogue(TextAsset csvFile)
	{
		//IL_019a: Expected Obj, but got I4
		//IL_01a3: Unknown result type (might be due to invalid IL or missing references)
		//IL_01a8: Expected I4, but got Unknown
		//IL_01bb: Expected Obj, but got I4
		//IL_0291: Expected Obj, but got I4
		//IL_029a: Unknown result type (might be due to invalid IL or missing references)
		//IL_029f: Expected I4, but got Unknown
		//IL_02ad: Expected Obj, but got I4
		List<Dialogue> list = dialogues;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
		}
		if (csvFile != null)
		{
			int num = PlayerPrefs.GetInt("Language", 1);
			string[] array = languageColumnPrefixes;
			string text = csvFile.text;
			string[] array2 = text.Split('\n');
			int num2 = 1;
			for (int num3 = 1; num3 < array2.Length; num3 = num2)
			{
				string value = array2[num2].Trim();
				if (!string.IsNullOrEmpty(value))
				{
					List<string> list2 = ParseCsvLine(array2[num2]);
					int num4 = Array.IndexOf((object[])languageColumnPrefixes, (object)array[num]);
					object obj = num4 * 2;
					int num5 = obj + 1;
					object obj2 = num5 + 1;
					if (list2._size > (nint)obj2)
					{
						string text2 = list2[num5];
						string text3 = text2.Trim();
						int index = num5 + 1;
						string text4 = list2[index];
						string text5 = text4.Trim();
						bool flag = string.IsNullOrEmpty(text5);
						bool flag2 = !flag;
						string dialogue = text5;
						string text6 = text3;
						if (!flag2)
						{
							int num6 = Array.IndexOf((object[])languageColumnPrefixes, (object)"EN");
							object obj3 = num6 * 2;
							int num7 = obj3 + 1;
							object obj4 = num7 + 1;
							bool flag3 = list2._size <= (nint)obj4;
							dialogue = text5;
							text6 = text3;
							if (!flag3)
							{
								string text7 = list2[num7];
								string text8 = text7.Trim();
								int index2 = num7 + 1;
								string text9 = list2[index2];
								string text10 = text9.Trim();
								dialogue = text10;
								text6 = text8;
							}
						}
						if (text6 == "$")
						{
							text6 = "";
						}
						Dialogue item = new Dialogue(text6, dialogue);
						dialogues.Add(item);
					}
				}
				num2++;
			}
		}
		else
		{
			Debug.LogError("csvFile is null! Pass a CSV file.");
		}
	}

	private static List<string> ParseCsvLine(string line)
	{
		//IL_0025: Expected Obj, but got I4
		//IL_017d: Expected Obj, but got I4
		//IL_025f: Expected Obj, but got I4
		//IL_021f: Expected Obj, but got I4
		//IL_022d: Expected Obj, but got I4
		//IL_0236: Unknown result type (might be due to invalid IL or missing references)
		//IL_023b: Expected I4, but got Unknown
		//IL_0244: Unknown result type (might be due to invalid IL or missing references)
		//IL_0249: Expected I4, but got Unknown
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
					string item = stringBuilder.ToString();
					list.Add(item);
					StringBuilder stringBuilder2 = stringBuilder.Clear();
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
						StringBuilder stringBuilder3 = stringBuilder.Append('"');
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
			StringBuilder stringBuilder4 = stringBuilder.Append(c);
			num2++;
			num++;
			num3 = num2;
		}
		string text = stringBuilder.ToString();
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
			int num4 = default;
			items[num4] = text;
		}
		return list;
	}

	private void OnOff(bool _flag)
	{
		GameObject gameObject = DialogueBox_Normal.gameObject;
		gameObject.SetActive(value: false);
		GameObject gameObject2 = DialogueBox_Arin.gameObject;
		gameObject2.SetActive(value: false);
		GameObject gameObject3 = DialogueBox_Narration.gameObject;
		gameObject3.SetActive(value: false);
		GameObject gameObject4 = DialogueText.gameObject;
		gameObject4.SetActive(_flag);
		GameObject gameObject5 = NameText.gameObject;
		gameObject5.SetActive(_flag);
		dialogueBlocker.SetActive(_flag);
		isDialogue = _flag;
		if (!_flag)
		{
			if (voice != null)
			{
				voice.Stop();
			}
			Action<string> speakerChanged = DialogueManager.m_SpeakerChanged;
			bool flag = DialogueManager.m_SpeakerChanged == null;
			nint num = 0;
			if (!flag)
			{
				num = ((Delegate)speakerChanged).method;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v319.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
			Action onDialogueEnd = OnDialogueEnd;
			OnDialogueEnd = null;
			OnDialogueLineStart = null;
			if (OnDialogueEnd != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v278.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
	}

	private void NextDialogue()
	{
		//IL_008a: Expected I, but got Obj
		int num = PlayerPrefs.GetInt("Language", 1);
		List<Dialogue> list = dialogues;
		if (count >= list._size)
		{
			return;
		}
		if (NameText != null)
		{
			Text nameText = NameText;
			Dialogue dialogue = dialogues[count];
			nint num2 = (nint)nameText;
			nameText.text = dialogue.name;
		}
		Dialogue dialogue2 = dialogues[count];
		Component component;
		if (dialogue2.name != "아린" && dialogue2.name != "Arin" && dialogue2.name != "アリン" && dialogue2.name != "雅琳")
		{
			if (!(dialogue2.name == ""))
			{
				GameObject gameObject = DialogueBox_Arin.gameObject;
				gameObject.SetActive(value: false);
				GameObject gameObject2 = DialogueBox_Narration.gameObject;
				gameObject2.SetActive(value: false);
				component = DialogueBox_Normal;
			}
			else
			{
				GameObject gameObject3 = DialogueBox_Normal.gameObject;
				gameObject3.SetActive(value: false);
				GameObject gameObject4 = DialogueBox_Arin.gameObject;
				gameObject4.SetActive(value: false);
				component = DialogueBox_Narration;
			}
		}
		else
		{
			GameObject gameObject5 = DialogueBox_Normal.gameObject;
			gameObject5.SetActive(value: false);
			GameObject gameObject6 = DialogueBox_Narration.gameObject;
			gameObject6.SetActive(value: false);
			component = DialogueBox_Arin;
		}
		GameObject gameObject7 = component.gameObject;
		gameObject7.SetActive(value: true);
		RectTransform component2 = DialogueText.GetComponent<RectTransform>();
		Vector2 vector = default;
		component2.sizeDelta = vector;
		RectTransform component3 = DialogueText.GetComponent<RectTransform>();
		component3.anchoredPosition = vector;
		Action<string> speakerChanged = DialogueManager.m_SpeakerChanged;
		if (DialogueManager.m_SpeakerChanged != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v707.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
		}
		CutCharsLeft = 0;
		HoldSeconds = 0f;
		Action<int> onDialogueLineStart = OnDialogueLineStart;
		if (OnDialogueLineStart != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v731 @ rcx_v19 (System.Action`1<System.Int32>)+18] (should have been resolved before IL gen)");
		}
		HoldSeconds = 0f;
		Dialogue dialogue3 = dialogues[count];
		_003CTypeDialogue_003Ed__46 obj = new _003CTypeDialogue_003Ed__46(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.dialogue = dialogue3.dialogue;
		obj.hold = HoldSeconds;
		obj.line = count;
		Coroutine coroutine = StartCoroutine(obj);
		int num3 = count + 1;
		count = num3;
	}

	[IteratorStateMachine(typeof(_003CTypeDialogue_003Ed__46))]
	private IEnumerator TypeDialogue(string dialogue, int line, float hold = 0f)
	{
		_003CTypeDialogue_003Ed__46 obj = new _003CTypeDialogue_003Ed__46(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.dialogue = dialogue;
		obj.hold = hold;
		obj.line = line;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CAutoNextAfterSkip_003Ed__47))]
	private IEnumerator AutoNextAfterSkip()
	{
		_003CAutoNextAfterSkip_003Ed__47 obj = new _003CAutoNextAfterSkip_003Ed__47(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private void Update()
	{
		//IL_0289: Expected Obj, but got I4
		//IL_0292: Expected Obj, but got I4
		//IL_02b2: Expected Obj, but got I
		if (!isDialogue || isHolding || (!Input.GetKeyDown(KeyCode.Space) && !Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.LeftControl) && !Input.GetKeyDown(KeyCode.RightControl)))
		{
			return;
		}
		if (isTyping)
		{
			if (CutCharsLeft > 0)
			{
				StopAllCoroutines();
				isTyping = false;
				CutCharsLeft = 0;
			}
			else if (isTyping)
			{
				StopAllCoroutines();
				int index = count - 1;
				Dialogue dialogue = dialogues[index];
				int baseFontSize = BaseFontSize;
				DialogueMarkup.Line line = DialogueMarkup.Parse(dialogue.dialogue, baseFontSize);
				string text = line.Build(2147483647);
				DialogueText.text = text;
				int index2 = count - 1;
				isTyping = false;
				Dialogue dialogue2 = dialogues[index2];
				string[] array = dialogue2.dialogue.Split('#');
				int num = array.Length - 1;
				StringSplitOptions stringSplitOptions = (StringSplitOptions)(typedMarks + 1);
				bool flag = (int)stringSplitOptions > num;
				object obj = 0;
				object obj2 = 0;
				if (!flag)
				{
					bool flag2;
					do
					{
						Action<int, int> pauseMarkReached = DialogueManager.m_PauseMarkReached;
						if (DialogueManager.m_PauseMarkReached != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v580 @ rcx_v23 (System.Action`2<System.Int32, System.Int32>)+28]");
							obj2 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v580 @ rcx_v23 (System.Action`2<System.Int32, System.Int32>)+18] (should have been resolved before IL gen)");
						}
						stringSplitOptions++;
						flag2 = (int)stringSplitOptions <= num;
						obj = obj2;
					}
					while (flag2);
				}
				typedMarks = num;
				Action<int> lineTyped = DialogueManager.m_LineTyped;
				if (DialogueManager.m_LineTyped != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v550 @ rcx_v27 (System.Action`1<System.Int32>)+18] (should have been resolved before IL gen)");
				}
				if (Input.GetKey(KeyCode.LeftControl) || Input.GetKey(KeyCode.RightControl))
				{
					_003CAutoNextAfterSkip_003Ed__47 obj3 = new _003CAutoNextAfterSkip_003Ed__47(0);
					obj3._003C_003E1__state = 0;
					obj3._003C_003E4__this = this;
					Coroutine coroutine = StartCoroutine(obj3);
				}
				return;
			}
		}
		List<Dialogue> list = dialogues;
		if (count >= list._size)
		{
			OnOff(_flag: false);
		}
		else
		{
			NextDialogue();
		}
	}

	public DialogueManager()
	{
		List<Dialogue> list = new List<Dialogue>();
		dialogues = list;
		charInterval = 0.03f;
		pauseTime = 0.5f;
		autoNextDelay = 0.05f;
		languageColumnPrefixes = new string[5] { "JP", "EN", "KR", "TC", "SC" };
	}
}
