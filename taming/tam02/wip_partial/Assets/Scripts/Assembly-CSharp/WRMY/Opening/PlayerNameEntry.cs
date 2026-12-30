using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Text;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Opening
{
	public static class PlayerNameEntry
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass13_0
		{
			public Button ok;

			public Text error;

			public InputField input;

			public int language;

			public int maxLength;

			public string pending;

			public Text checkText;

			public Image check;

			public bool done;

			internal void _003CRun_003Eb__2(string _)
			{
				if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter))
				{
					Submit();
				}
				void Submit()
				{
					//IL_038d: Expected Obj, but got I
					//IL_0392: Expected I, but got Obj
					//IL_0324: Expected Obj, but got I
					//IL_0093: Expected Obj, but got I4
					//IL_009c: Expected Obj, but got I4
					//IL_00aa: Expected I, but got Obj
					//IL_02ca: Expected I, but got Obj
					//IL_02da: Expected Obj, but got I
					//IL_02fc: Expected Obj, but got I4
					//IL_00d0: Expected Obj, but got I4
					//IL_00de: Expected I, but got Obj
					//IL_0171: Expected Obj, but got I4
					//IL_00f4: Expected I, but got Obj
					//IL_0104: Expected Obj, but got I
					//IL_0125: Expected I, but got Obj
					//IL_012e: Expected Obj, but got I4
					//IL_013e: Expected Obj, but got I
					//IL_0146: Expected I, but got Obj
					//IL_01c2: Expected Obj, but got I4
					//IL_01d3: Expected I, but got Obj
					//IL_01e9: Expected I, but got Obj
					//IL_01f9: Expected Obj, but got I
					//IL_022b: Expected I, but got Obj
					//IL_0266: Expected I, but got Obj
					InputField inputField = input;
					bool flag = (object)input == null;
					IntPtr intPtr = default;
					object[] array = (object[])(nint)intPtr;
					nint num = (nint)this;
					if (!flag)
					{
						string text = Clean(inputField.m_Text);
						string text2 = Problem(text, language);
						object obj2;
						if (text2 != null)
						{
							object[] array2 = new object[1];
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							IntPtr intPtr2 = default;
							if (intPtr2 != (IntPtr)0)
							{
								nint num2 = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v399 @ rdx_v18 (Il2CppClass<System.Object[]>)+40]");
								object[] array3 = (object[])0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj = default;
								bool flag2 = obj == null;
								obj2 = 0;
								nint num3 = intPtr2;
								if (flag2)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj3 = default;
									throw obj3;
								}
							}
							array2[0] = (nint)intPtr2;
							string text3 = UIText.Format(text2, array2);
							error.text = text3;
							input.ActivateInputField();
							return;
						}
						pending = text;
						Text text4 = checkText;
						object[] array4 = new object[1];
						bool flag3 = array4 == null;
						obj2 = 0;
						array = (object[])1;
						num = (nint)typeof(object[]);
						if (!flag3)
						{
							bool flag4 = text == null;
							object[] array3 = (object[])1;
							nint num3 = (nint)typeof(object[]);
							if (!flag4)
							{
								nint num4 = (nint)array4;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ rdx_v29 (Il2CppClass<System.Object[]>)+40]");
								array3 = (object[])0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj4 = default;
								bool flag5 = obj4 == null;
								num3 = (nint)text;
								obj2 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ rdx_v29 (Il2CppClass<System.Object[]>)+40]");
								array = (object[])0;
								num = (nint)text;
								if (flag5)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									IntPtr intPtr3 = default;
									throw intPtr3;
								}
							}
							bool flag6 = array4.Length <= 0;
							obj2 = 0;
							if (flag6)
							{
								throw new IndexOutOfRangeException();
							}
							array4[0] = text;
							string text5 = UIText.Format("ui.name.check", array4);
							bool flag7 = (object)checkText == null;
							obj2 = 0;
							array = array4;
							num = unchecked((nint)"ui.name.check");
							if (!flag7)
							{
								nint num5 = (nint)text4;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v477 @ r8_v13 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
								obj2 = 0;
								checkText.text = text5;
								bool flag8 = (object)check == null;
								array = (object[])(object)text5;
								num = (nint)check;
								if (!flag8)
								{
									GameObject gameObject = check.gameObject;
									bool flag9 = (object)gameObject == null;
									array = null;
									num = (nint)check;
									if (!flag9)
									{
										gameObject.SetActive(value: true);
										return;
									}
								}
							}
						}
					}
					throw new NullReferenceException();
				}
			}

			internal void _003CRun_003Eb__3()
			{
				GameObject gameObject = check.gameObject;
				gameObject.SetActive(value: false);
				input.ActivateInputField();
			}

			internal void _003CRun_003Eb__4()
			{
				if (DataManager.instance != null)
				{
					DataManager instance = DataManager.instance;
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer != null)
					{
						nowPlayer.playerName = pending;
					}
				}
				done = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003CRun_003Ed__13 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform parent;

			public Font font;

			private _003C_003Ec__DisplayClass13_0 _003C_003E8__1;

			private RectTransform _003Croot_003E5__2;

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
			public _003CRun_003Ed__13(int _003C_003E1__state)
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
				//IL_0008: Expected Obj, but got Ref
				//IL_01b4: Expected I4, but got I8
				//IL_01c9: Unknown result type (might be due to invalid IL or missing references)
				//IL_01ce: Expected Obj, but got Unknown
				//IL_01fb: Expected I, but got Obj
				//IL_001d: Expected Obj, but got I4
				//IL_0078: Expected I4, but got I8
				//IL_0243: Expected I, but got Obj
				//IL_0286: Expected I, but got Obj
				//IL_005a: Expected I4, but got I8
				//IL_00d9: Expected I, but got Obj
				//IL_0313: Expected VT, but got I
				//IL_036b: Expected F4, but got I4
				//IL_037f: Expected I, but got Obj
				//IL_03c3: Expected F4, but got I4
				//IL_03d2: Expected I, but got Obj
				//IL_0441: Expected VT, but got Ref
				//IL_0492: Expected Obj, but got VT
				//IL_049c: Expected I, but got Obj
				//IL_04e5: Expected Obj, but got VT
				//IL_04ea: Expected I, but got Obj
				//IL_058c: Expected I, but got Obj
				//IL_0609: Expected VT, but got Ref
				//IL_0674: Expected I, but got Obj
				//IL_070e: Expected VT, but got I
				//IL_0773: Expected I, but got Obj
				//IL_07fb: Expected VT, but got I
				//IL_085e: Expected I, but got Obj
				//IL_08cb: Expected I, but got Obj
				//IL_08e6: Expected Obj, but got I4
				//IL_0915: Expected I, but got Obj
				//IL_0935: Expected Obj, but got I4
				//IL_096e: Expected I, but got Obj
				//IL_0989: Expected Obj, but got I4
				//IL_09bb: Expected I, but got Obj
				//IL_09db: Expected Obj, but got I4
				//IL_0a14: Expected I, but got Obj
				//IL_0a39: Expected Obj, but got I4
				//IL_0a6d: Expected I, but got Obj
				//IL_0a95: Expected Obj, but got I4
				//IL_0af1: Expected Obj, but got I4
				//IL_0b4c: Expected Obj, but got I4
				//IL_0b82: Expected I, but got Obj
				//IL_0bbf: Expected I, but got Obj
				//IL_0bcc: Expected Obj, but got I4
				//IL_0bec: Expected Obj, but got I4
				//IL_0c25: Expected I, but got Obj
				//IL_0c40: Expected Obj, but got I4
				//IL_0c50: Expected VT, but got I
				//IL_0c82: Expected I, but got Obj
				//IL_0cab: Expected VT, but got Ref
				//IL_0cbd: Expected Obj, but got I4
				//IL_0cf6: Expected I, but got VT
				//IL_0d11: Expected Obj, but got I4
				//IL_0d43: Expected I, but got VT
				//IL_0d64: Expected Obj, but got I4
				//IL_0e0a: Expected VT, but got I
				//IL_0e18: Expected VT, but got Ref
				//IL_0ebd: Expected Obj, but got I
				//IL_0f27: Expected I, but got Obj
				//IL_105e: Expected I, but got Obj
				//IL_10b1: Expected I, but got Obj
				//IL_118e: Expected I, but got Obj
				//IL_11e1: Expected I, but got Obj
				//IL_12be: Expected I, but got Obj
				//IL_1317: Expected I, but got Obj
				//IL_1353: Expected I, but got Obj
				//IL_13a6: Expected I, but got Obj
				//IL_1485: Expected I, but got Obj
				//IL_14ef: Expected I, but got Obj
				//IL_153c: Expected I, but got Obj
				//IL_1549: Expected Obj, but got I
				//IL_1565: Expected Obj, but got I
				//IL_15a9: Expected I, but got Obj
				//IL_15b6: Expected Obj, but got I
				//IL_26cf: Expected I, but got Obj
				//IL_165b: Expected VT, but got I
				//IL_1669: Expected VT, but got Ref
				//IL_16c4: Expected Obj, but got VT
				//IL_16ce: Expected I, but got Obj
				//IL_16f0: Unknown result type (might be due to invalid IL or missing references)
				//IL_16f5: Expected Obj, but got Unknown
				//IL_1733: Expected Obj, but got VT
				//IL_173b: Expected I, but got Obj
				//IL_1773: Expected Obj, but got VT
				//IL_177b: Expected I, but got Obj
				//IL_17e4: Expected F4, but got I4
				//IL_17ee: Expected I, but got Obj
				//IL_180c: Expected Obj, but got I
				//IL_1831: Expected F4, but got I4
				//IL_183b: Expected I, but got Obj
				//IL_1851: Expected I, but got Obj
				//IL_1861: Expected Obj, but got I
				//IL_1872: Expected Obj, but got I
				//IL_189b: Expected F4, but got I4
				//IL_18d4: Expected F4, but got I4
				//IL_191a: Expected VT, but got I
				//IL_1995: Expected F4, but got I4
				//IL_199d: Expected I, but got Obj
				//IL_19d4: Expected F4, but got I4
				//IL_19dc: Expected I, but got Obj
				//IL_19ec: Expected Obj, but got I
				//IL_1a0b: Expected Obj, but got I
				//IL_1a30: Expected F4, but got I4
				//IL_1a35: Expected I, but got Obj
				//IL_1a45: Expected Obj, but got I
				//IL_1ae0: Expected I, but got VT
				//IL_1b2c: Expected I, but got VT
				//IL_1b3c: Expected Obj, but got I
				//IL_1b60: Expected Obj, but got I
				//IL_1ba2: Expected I, but got VT
				//IL_1bb2: Expected Obj, but got I
				//IL_1bfb: Expected I, but got VT
				//IL_1c91: Expected I, but got Obj
				//IL_1cf5: Expected I, but got Obj
				//IL_271d: Expected I, but got Obj
				//IL_1dd3: Expected I, but got VT
				//IL_1e1e: Expected I, but got VT
				//IL_1e2e: Expected Obj, but got I
				//IL_1e4d: Expected Obj, but got I
				//IL_1eba: Expected I, but got Obj
				//IL_1f1e: Expected I, but got Obj
				//IL_276b: Expected I, but got Obj
				//IL_1ffc: Expected I, but got VT
				//IL_2047: Expected I, but got VT
				//IL_2057: Expected Obj, but got I
				//IL_2076: Expected Obj, but got I
				//IL_20ac: Expected I, but got Obj
				//IL_20bc: Expected Obj, but got I
				//IL_2116: Expected I, but got Obj
				//IL_2133: Unknown result type (might be due to invalid IL or missing references)
				//IL_2138: Expected Obj, but got Unknown
				//IL_217a: Expected I, but got Obj
				//IL_21d0: Expected I, but got Obj
				//IL_2229: Expected Obj, but got I
				//IL_2233: Expected I, but got Obj
				//IL_2292: Expected Obj, but got I
				//IL_229a: Expected I, but got Obj
				//IL_22f2: Expected Obj, but got I
				//IL_22fa: Expected I, but got Obj
				//IL_2353: Expected Obj, but got I
				//IL_235d: Expected I, but got Obj
				//IL_23bc: Expected Obj, but got I
				//IL_23c4: Expected I, but got Obj
				//IL_241c: Expected Obj, but got I
				//IL_2424: Expected I, but got Obj
				//IL_247d: Expected Obj, but got I
				//IL_2487: Expected I, but got Obj
				//IL_24fa: Expected Obj, but got I
				//IL_2504: Expected I, but got Obj
				//IL_2577: Expected Obj, but got I
				//IL_2581: Expected I, but got Obj
				//IL_25dd: Expected I, but got Obj
				object obj2 = default;
				object obj = (object)(&obj2);
				bool flag = _003C_003E1__state == 0;
				nint num;
				InputField inputField;
				if (!flag)
				{
					inputField = (InputField)(_003C_003E1__state - 1);
					if (!flag)
					{
						if ((nint)inputField == 1)
						{
							_003C_003E1__state = -1;
							goto IL_00de;
						}
						goto IL_0197;
					}
					_003C_003Ec__DisplayClass13_0 obj3 = _003C_003E8__1;
					_003C_003E1__state = -1;
					if (_003C_003E8__1 != null)
					{
						inputField = obj3.input;
						if ((object)obj3.input != null)
						{
							obj3.input.ActivateInputField();
							num = unchecked((nint)null);
							goto IL_00de;
						}
					}
					goto IL_2655;
				}
				_003C_003E1__state = -1;
				_003C_003Ec__DisplayClass13_0 CS_0024_003C_003E8__locals27 = new _003C_003Ec__DisplayClass13_0();
				inputField = (InputField)(this + 48);
				_003C_003E8__1 = CS_0024_003C_003E8__locals27;
				_003C_003Ec__DisplayClass13_0 obj4 = _003C_003E8__1;
				bool flag2 = _003C_003E8__1 == null;
				num = (nint)CS_0024_003C_003E8__locals27;
				if (!flag2)
				{
					obj4.done = false;
					_003C_003Ec__DisplayClass13_0 obj5 = _003C_003E8__1;
					int language = UIText.Language;
					bool flag3 = _003C_003E8__1 == null;
					num = (nint)CS_0024_003C_003E8__locals27;
					inputField = null;
					if (!flag3)
					{
						obj5.language = language;
						_003C_003Ec__DisplayClass13_0 obj6 = _003C_003E8__1;
						bool flag4 = _003C_003E8__1 == null;
						num = (nint)CS_0024_003C_003E8__locals27;
						inputField = null;
						if (!flag4)
						{
							int maxLength = MaxLengthFor(obj6.language);
							obj6.maxLength = maxLength;
							RectTransform rectTransform = NewRect("NameEntry", parent);
							_003Croot_003E5__2 = rectTransform;
							Stretch(_003Croot_003E5__2);
							string text = UIText.Get("ui.name.title");
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
							Vector2 vector = (Vector2)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
							_ = 0;
							int size = default;
							Color color = default;
							Text text2 = NewText("Title", _003Croot_003E5__2, this.font, text, size, color);
							bool flag5 = (object)text2 == null;
							string text3 = text;
							float num2 = 0f;
							Font font = this.font;
							num = (nint)_003Croot_003E5__2;
							inputField = (InputField)(object)"Title";
							if (!flag5)
							{
								RectTransform rectTransform2 = text2.rectTransform;
								bool flag6 = (object)rectTransform2 == null;
								text3 = text;
								num2 = 0f;
								font = this.font;
								num = unchecked((nint)null);
								inputField = (InputField)(object)text2;
								if (!flag6)
								{
									Vector2 vector2 = default;
									rectTransform2.pivot = vector2;
									rectTransform2.anchorMax = vector2;
									rectTransform2.anchorMin = vector2;
									rectTransform2.anchoredPosition = vector2;
									rectTransform2.sizeDelta = vector2;
									Color color2 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
									vector = (Vector2)Panel;
									_ = Panel;
									Image image = NewImage("Box", _003Croot_003E5__2, color2);
									bool flag7 = (object)image == null;
									text3 = null;
									num2 = 190f;
									font = (Font)color2;
									num = (nint)_003Croot_003E5__2;
									inputField = (InputField)(object)"Box";
									if (!flag7)
									{
										RectTransform rectTransform3 = image.rectTransform;
										bool flag8 = (object)rectTransform3 == null;
										text3 = null;
										num2 = 190f;
										font = (Font)color2;
										num = unchecked((nint)null);
										inputField = (InputField)(object)image;
										if (!flag8)
										{
											rectTransform3.pivot = vector2;
											rectTransform3.anchorMax = vector2;
											rectTransform3.anchorMin = vector2;
											rectTransform3.anchoredPosition = vector2;
											rectTransform3.sizeDelta = vector2;
											GameObject gameObject = image.gameObject;
											bool flag9 = (object)gameObject == null;
											text3 = null;
											vector = vector2;
											num2 = 92f;
											font = null;
											num = unchecked((nint)null);
											inputField = (InputField)(object)image;
											if (!flag9)
											{
												Outline outline = gameObject.AddComponent<Outline>();
												bool flag10 = (object)outline == null;
												text3 = null;
												vector = vector2;
												num2 = 92f;
												font = null;
												num = 0;
												inputField = (InputField)(object)typeof(PlayerNameEntry);
												if (!flag10)
												{
													Color effectColor = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
													_ = Edge;
													outline.effectColor = effectColor;
													outline.effectDistance = vector2;
													_003C_003Ec__DisplayClass13_0 obj7 = _003C_003E8__1;
													GameObject gameObject2 = image.gameObject;
													bool flag11 = (object)gameObject2 == null;
													text3 = null;
													vector = vector2;
													num2 = -2f;
													font = null;
													num = unchecked((nint)null);
													inputField = (InputField)(object)image;
													if (!flag11)
													{
														InputField input = gameObject2.AddComponent<InputField>();
														bool flag12 = _003C_003E8__1 == null;
														text3 = null;
														vector = vector2;
														num2 = -2f;
														font = null;
														num = 0;
														inputField = (InputField)(object)gameObject2;
														if (!flag12)
														{
															obj7.input = input;
															RectTransform rectTransform4 = image.rectTransform;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
															vector = (Vector2)0;
															font = this.font;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
															_ = 0;
															Text text4 = NewText("Text", rectTransform4, this.font, "", size, color);
															bool flag13 = (object)text4 == null;
															text3 = "";
															num2 = -2f;
															num = (nint)rectTransform4;
															inputField = (InputField)(object)"Text";
															if (!flag13)
															{
																RectTransform rectTransform5 = text4.rectTransform;
																Stretch(rectTransform5, 24f);
																text4.supportRichText = false;
																text4.horizontalOverflow = HorizontalWrapMode.Overflow;
																RectTransform rectTransform6 = image.rectTransform;
																string text5 = UIText.Get("ui.name.placeholder");
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45300]");
																vector = (Vector2)0;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45300]");
																_ = 0;
																Text text6 = NewText("Placeholder", rectTransform6, this.font, text5, size, color);
																bool flag14 = (object)text6 == null;
																text3 = text5;
																num2 = 24f;
																font = this.font;
																num = (nint)rectTransform6;
																inputField = (InputField)(object)"Placeholder";
																if (!flag14)
																{
																	RectTransform rectTransform7 = text6.rectTransform;
																	Stretch(rectTransform7, 24f);
																	inputField = (InputField)(object)_003C_003E8__1;
																	bool flag15 = _003C_003E8__1 == null;
																	text3 = text5;
																	num2 = 24f;
																	font = null;
																	num = unchecked((nint)null);
																	if (!flag15)
																	{
																		inputField = (InputField)((Selectable)inputField).m_EnableCalled;
																		bool flag16 = !((Selectable)inputField).m_EnableCalled;
																		text3 = text5;
																		num2 = 24f;
																		font = null;
																		num = unchecked((nint)null);
																		if (!flag16)
																		{
																			((InputField)((Selectable)inputField).m_EnableCalled).textComponent = text4;
																			inputField = (InputField)(object)_003C_003E8__1;
																			bool flag17 = _003C_003E8__1 == null;
																			text3 = text5;
																			num2 = 24f;
																			font = null;
																			num = (nint)text4;
																			if (!flag17)
																			{
																				inputField = (InputField)((Selectable)inputField).m_EnableCalled;
																				bool flag18 = !((Selectable)inputField).m_EnableCalled;
																				text3 = text5;
																				num2 = 24f;
																				font = null;
																				num = (nint)text4;
																				if (!flag18)
																				{
																					((InputField)((Selectable)inputField).m_EnableCalled).placeholder = text6;
																					InputField inputField2 = (InputField)(object)_003C_003E8__1;
																					bool flag19 = _003C_003E8__1 == null;
																					text3 = text5;
																					num2 = 24f;
																					font = null;
																					num = (nint)text6;
																					inputField = (InputField)(object)_003C_003E8__1;
																					if (!flag19)
																					{
																						inputField = (InputField)((Selectable)inputField2).m_EnableCalled;
																						bool flag20 = !((Selectable)inputField2).m_EnableCalled;
																						text3 = text5;
																						num2 = 24f;
																						font = null;
																						num = (nint)_003C_003E8__1;
																						if (!flag20)
																						{
																							bool enableCalled = ((Selectable)inputField2).m_EnableCalled;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v896 @ rcx_v66 (UnityEngine.UI.InputField)+2C]");
																							((InputField)enableCalled).characterLimit = 0;
																							inputField = (InputField)(object)_003C_003E8__1;
																							bool flag21 = _003C_003E8__1 == null;
																							text3 = text5;
																							num2 = 24f;
																							font = null;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v896 @ rcx_v66 (UnityEngine.UI.InputField)+2C]");
																							num = 0;
																							if (!flag21)
																							{
																								inputField = (InputField)((Selectable)inputField).m_EnableCalled;
																								bool flag22 = !((Selectable)inputField).m_EnableCalled;
																								text3 = text5;
																								num2 = 24f;
																								font = null;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v896 @ rcx_v66 (UnityEngine.UI.InputField)+2C]");
																								num = 0;
																								if (!flag22)
																								{
																									((InputField)((Selectable)inputField).m_EnableCalled).lineType = InputField.LineType.SingleLine;
																									inputField = (InputField)(object)_003C_003E8__1;
																									bool flag23 = _003C_003E8__1 == null;
																									text3 = text5;
																									num2 = 24f;
																									font = null;
																									num = unchecked((nint)null);
																									if (!flag23)
																									{
																										bool flag24 = !((Selectable)inputField).m_EnableCalled;
																										text3 = text5;
																										num2 = 24f;
																										font = null;
																										num = unchecked((nint)null);
																										inputField = (InputField)((Selectable)inputField).m_EnableCalled;
																										if (!flag24)
																										{
																											((Selectable)((Selectable)inputField).m_EnableCalled).targetGraphic = image;
																											inputField = (InputField)(object)_003C_003E8__1;
																											bool flag25 = _003C_003E8__1 == null;
																											text3 = text5;
																											num2 = 24f;
																											font = null;
																											num = (nint)image;
																											if (!flag25)
																											{
																												inputField = (InputField)((Selectable)inputField).m_EnableCalled;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
																												vector = (Vector2)0;
																												bool flag26 = !((Selectable)inputField).m_EnableCalled;
																												text3 = text5;
																												num2 = 24f;
																												font = null;
																												num = (nint)image;
																												if (!flag26)
																												{
																													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
																													_ = 0;
																													Color color3 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
																													((InputField)((Selectable)inputField).m_EnableCalled).caretColor = color3;
																													inputField = (InputField)(object)_003C_003E8__1;
																													bool flag27 = _003C_003E8__1 == null;
																													text3 = text5;
																													num2 = 24f;
																													font = null;
																													num = (nint)color3;
																													if (!flag27)
																													{
																														inputField = (InputField)((Selectable)inputField).m_EnableCalled;
																														bool flag28 = !((Selectable)inputField).m_EnableCalled;
																														text3 = text5;
																														num2 = 24f;
																														font = null;
																														num = (nint)color3;
																														if (!flag28)
																														{
																															((InputField)((Selectable)inputField).m_EnableCalled).customCaretColor = true;
																															_003C_003Ec__DisplayClass13_0 obj8 = _003C_003E8__1;
																															bool flag29 = _003C_003E8__1 == null;
																															text3 = text5;
																															num2 = 24f;
																															font = null;
																															num = 1;
																															if (!flag29)
																															{
																																inputField = obj8.input;
																																bool flag30 = (object)obj8.input == null;
																																text3 = text5;
																																num2 = 24f;
																																font = null;
																																num = 1;
																																if (!flag30)
																																{
																																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F452F0]");
																																	vector = (Vector2)0;
																																	Color selectionColor = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
																																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F452F0]");
																																	_ = 0;
																																	obj8.input.selectionColor = selectionColor;
																																	object[] array = new object[1];
																																	inputField = (InputField)(object)_003C_003E8__1;
																																	bool flag31 = _003C_003E8__1 == null;
																																	text3 = text5;
																																	num2 = 24f;
																																	font = null;
																																	num = 1;
																																	if (!flag31)
																																	{
																																		num = (nint)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 103));
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+2C]");
																																		_ = 0;
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
																																		inputField = (InputField)0;
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
																																		bool flag32 = array == null;
																																		text3 = text5;
																																		num2 = 24f;
																																		font = null;
																																		if (!flag32)
																																		{
																																			InputField inputField3 = default;
																																			bool flag33 = (object)inputField3 == null;
																																			nint num3 = num;
																																			if (!flag33)
																																			{
																																				nint num4 = (nint)array;
																																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2128 @ rdx_v141 (Il2CppClass<System.Object[]>)+40]");
																																				num3 = 0;
																																				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																																				object obj9 = default;
																																				bool flag34 = obj9 == null;
																																				text3 = text5;
																																				num2 = 24f;
																																				font = null;
																																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2128 @ rdx_v141 (Il2CppClass<System.Object[]>)+40]");
																																				num = 0;
																																				inputField = inputField3;
																																				if (flag34)
																																				{
																																					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																																					object obj10 = default;
																																					throw obj10;
																																				}
																																			}
																																			bool flag35 = array.Length <= 0;
																																			text3 = text5;
																																			num2 = 24f;
																																			font = null;
																																			nint num5 = num3;
																																			if (flag35)
																																			{
																																				IndexOutOfRangeException ex = new IndexOutOfRangeException();
																																				goto IL_27a0;
																																			}
																																			array[0] = inputField3;
																																			string text7 = UIText.Format("ui.name.rule", array);
																																			vector = (Vector2)Dim;
																																			_ = Dim;
																																			Text text8 = NewText("Rule", _003Croot_003E5__2, this.font, text7, size, color);
																																			bool flag36 = (object)text8 == null;
																																			text3 = text7;
																																			num2 = 24f;
																																			font = this.font;
																																			num = (nint)_003Croot_003E5__2;
																																			inputField = (InputField)(object)"Rule";
																																			if (!flag36)
																																			{
																																				RectTransform rectTransform8 = text8.rectTransform;
																																				bool flag37 = (object)rectTransform8 == null;
																																				text3 = text7;
																																				num2 = 24f;
																																				font = this.font;
																																				num = unchecked((nint)null);
																																				inputField = (InputField)(object)text8;
																																				if (!flag37)
																																				{
																																					rectTransform8.pivot = vector2;
																																					rectTransform8.anchorMax = vector2;
																																					rectTransform8.anchorMin = vector2;
																																					rectTransform8.anchoredPosition = vector2;
																																					rectTransform8.sizeDelta = vector2;
																																					string text9 = UIText.Get("ui.name.notice");
																																					vector = (Vector2)Warn;
																																					_ = Warn;
																																					Text text10 = NewText("Notice", _003Croot_003E5__2, this.font, text9, size, color);
																																					bool flag38 = (object)text10 == null;
																																					text3 = text9;
																																					num2 = 40f;
																																					font = this.font;
																																					num = (nint)_003Croot_003E5__2;
																																					inputField = (InputField)(object)"Notice";
																																					if (!flag38)
																																					{
																																						RectTransform rectTransform9 = text10.rectTransform;
																																						bool flag39 = (object)rectTransform9 == null;
																																						text3 = text9;
																																						num2 = 40f;
																																						font = this.font;
																																						num = unchecked((nint)null);
																																						inputField = (InputField)(object)text10;
																																						if (!flag39)
																																						{
																																							rectTransform9.pivot = vector2;
																																							rectTransform9.anchorMax = vector2;
																																							rectTransform9.anchorMin = vector2;
																																							rectTransform9.anchoredPosition = vector2;
																																							rectTransform9.sizeDelta = vector2;
																																							font = this.font;
																																							_003C_003Ec__DisplayClass13_0 obj11 = _003C_003E8__1;
																																							vector = (Vector2)ErrorColor;
																																							_ = ErrorColor;
																																							Text text11 = NewText("Error", _003Croot_003E5__2, this.font, "", size, color);
																																							bool flag40 = _003C_003E8__1 == null;
																																							text3 = "";
																																							num2 = -64f;
																																							num = (nint)_003Croot_003E5__2;
																																							inputField = (InputField)(object)"Error";
																																							if (!flag40)
																																							{
																																								obj11.error = text11;
																																								inputField = (InputField)(object)_003C_003E8__1;
																																								bool flag41 = _003C_003E8__1 == null;
																																								text3 = "";
																																								num2 = -64f;
																																								num = (nint)text11;
																																								if (!flag41)
																																								{
																																									bool flag42 = ((MonoBehaviour)inputField).m_CancellationTokenSource == null;
																																									text3 = "";
																																									num2 = -64f;
																																									num = (nint)text11;
																																									inputField = (InputField)(object)((MonoBehaviour)inputField).m_CancellationTokenSource;
																																									if (!flag42)
																																									{
																																										RectTransform rectTransform10 = ((Graphic)(object)((MonoBehaviour)inputField).m_CancellationTokenSource).rectTransform;
																																										bool flag43 = (object)rectTransform10 == null;
																																										text3 = "";
																																										num2 = -64f;
																																										num = unchecked((nint)null);
																																										inputField = (InputField)(object)((MonoBehaviour)inputField).m_CancellationTokenSource;
																																										if (!flag43)
																																										{
																																											rectTransform10.pivot = vector2;
																																											rectTransform10.anchorMax = vector2;
																																											rectTransform10.anchorMin = vector2;
																																											rectTransform10.anchoredPosition = vector2;
																																											rectTransform10.sizeDelta = vector2;
																																											_003C_003Ec__DisplayClass13_0 obj12 = _003C_003E8__1;
																																											string text12 = UIText.Get("ui.name.ok");
																																											Button button = NewButton("OK", _003Croot_003E5__2, this.font, text12);
																																											bool flag44 = _003C_003E8__1 == null;
																																											text3 = text12;
																																											vector = vector2;
																																											num2 = -118f;
																																											font = this.font;
																																											num = (nint)_003Croot_003E5__2;
																																											inputField = (InputField)(object)"OK";
																																											if (!flag44)
																																											{
																																												obj12.ok = button;
																																												inputField = (InputField)(object)_003C_003E8__1;
																																												bool flag45 = _003C_003E8__1 == null;
																																												text3 = text12;
																																												vector = vector2;
																																												num2 = -118f;
																																												font = this.font;
																																												num = (nint)button;
																																												if (!flag45)
																																												{
																																													bool flag46 = ((UnityEngine.Object)inputField).m_CachedPtr == (IntPtr)0;
																																													text3 = text12;
																																													vector = vector2;
																																													num2 = -118f;
																																													font = this.font;
																																													num = (nint)button;
																																													inputField = (InputField)(nint)((UnityEngine.Object)inputField).m_CachedPtr;
																																													if (!flag46)
																																													{
																																														Transform transform = ((Component)(nint)((UnityEngine.Object)inputField).m_CachedPtr).transform;
																																														bool flag47 = (object)transform == null;
																																														text3 = text12;
																																														vector = vector2;
																																														num2 = -118f;
																																														font = this.font;
																																														num = (nint)typeof(RectTransform);
																																														inputField = (InputField)(nint)((UnityEngine.Object)inputField).m_CachedPtr;
																																														if (!flag47)
																																														{
																																															bool flag48 = (object)transform.GetType() != typeof(RectTransform);
																																															Transform transform2 = null;
																																															if (!flag48)
																																															{
																																																transform2 = transform;
																																															}
																																															bool flag49 = (object)transform2 == null;
																																															text3 = text12;
																																															vector = vector2;
																																															num2 = -118f;
																																															font = this.font;
																																															num5 = (nint)typeof(RectTransform);
																																															if (flag49)
																																															{
																																																goto IL_2781;
																																															}
																																															((RectTransform)transform2).pivot = vector2;
																																															((RectTransform)transform2).anchorMax = vector2;
																																															((RectTransform)transform2).anchorMin = vector2;
																																															((RectTransform)transform2).anchoredPosition = vector2;
																																															((RectTransform)transform2).sizeDelta = vector2;
																																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45320]");
																																															vector = (Vector2)0;
																																															Color color4 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
																																															_003C_003Ec__DisplayClass13_0 obj13 = _003C_003E8__1;
																																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45320]");
																																															_ = 0;
																																															Image image2 = NewImage("Check", _003Croot_003E5__2, color4);
																																															bool flag50 = _003C_003E8__1 == null;
																																															text3 = null;
																																															num2 = -220f;
																																															font = (Font)color4;
																																															num = (nint)_003Croot_003E5__2;
																																															inputField = (InputField)(object)"Check";
																																															if (!flag50)
																																															{
																																																inputField = (InputField)(_003C_003E8__1 + 64);
																																																obj13.check = image2;
																																																_003C_003Ec__DisplayClass13_0 obj14 = _003C_003E8__1;
																																																bool flag51 = _003C_003E8__1 == null;
																																																text3 = null;
																																																num2 = -220f;
																																																font = (Font)color4;
																																																num = (nint)image2;
																																																if (!flag51)
																																																{
																																																	bool flag52 = (object)obj14.check == null;
																																																	text3 = null;
																																																	num2 = -220f;
																																																	font = (Font)color4;
																																																	num = (nint)image2;
																																																	inputField = (InputField)(object)obj14.check;
																																																	if (!flag52)
																																																	{
																																																		RectTransform rectTransform11 = obj14.check.rectTransform;
																																																		Stretch(rectTransform11);
																																																		inputField = (InputField)(object)_003C_003E8__1;
																																																		bool flag53 = _003C_003E8__1 == null;
																																																		text3 = null;
																																																		num2 = 0f;
																																																		font = null;
																																																		num = unchecked((nint)null);
																																																		if (!flag53)
																																																		{
																																																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																			inputField = (InputField)0;
																																																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																			bool flag54 = (nint)0 == 0;
																																																			text3 = null;
																																																			num2 = 0f;
																																																			font = null;
																																																			num = unchecked((nint)null);
																																																			if (!flag54)
																																																			{
																																																				nint num6 = (nint)inputField;
																																																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2295 @ r8_v66 (Il2CppClass<UnityEngine.UI.InputField>)+2D0]");
																																																				font = (Font)0;
																																																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																				((Selectable)0).InstantClearState();
																																																				_003C_003Ec__DisplayClass13_0 obj15 = _003C_003E8__1;
																																																				bool flag55 = _003C_003E8__1 == null;
																																																				text3 = null;
																																																				num2 = 0f;
																																																				num = 1;
																																																				if (!flag55)
																																																				{
																																																					bool flag56 = (object)obj15.check == null;
																																																					text3 = null;
																																																					num2 = 0f;
																																																					num = 1;
																																																					inputField = (InputField)(object)obj15.check;
																																																					if (!flag56)
																																																					{
																																																						RectTransform rectTransform12 = obj15.check.rectTransform;
																																																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
																																																						vector = (Vector2)0;
																																																						font = this.font;
																																																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
																																																						_ = 0;
																																																						Text text13 = (obj15.checkText = NewText("Text", rectTransform12, this.font, "", size, color));
																																																						inputField = (InputField)(object)_003C_003E8__1;
																																																						bool flag57 = _003C_003E8__1 == null;
																																																						text3 = "";
																																																						num2 = 0f;
																																																						num = (nint)text13;
																																																						if (!flag57)
																																																						{
																																																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+38]");
																																																							bool flag58 = (nint)0 == 0;
																																																							text3 = "";
																																																							num2 = 0f;
																																																							num = (nint)text13;
																																																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+38]");
																																																							inputField = (InputField)0;
																																																							if (!flag58)
																																																							{
																																																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+38]");
																																																								RectTransform rectTransform13 = ((Graphic)0).rectTransform;
																																																								bool flag59 = (object)rectTransform13 == null;
																																																								text3 = "";
																																																								num2 = 0f;
																																																								num = unchecked((nint)null);
																																																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+38]");
																																																								inputField = (InputField)0;
																																																								if (!flag59)
																																																								{
																																																									rectTransform13.pivot = vector2;
																																																									rectTransform13.anchorMax = vector2;
																																																									rectTransform13.anchorMin = vector2;
																																																									rectTransform13.anchoredPosition = vector2;
																																																									rectTransform13.sizeDelta = vector2;
																																																									inputField = (InputField)(object)_003C_003E8__1;
																																																									bool flag60 = _003C_003E8__1 == null;
																																																									text3 = "";
																																																									vector = vector2;
																																																									num2 = 220f;
																																																									font = null;
																																																									num = (nint)vector2;
																																																									if (!flag60)
																																																									{
																																																										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+38]");
																																																										bool flag61 = (nint)0 == 0;
																																																										text3 = "";
																																																										vector = vector2;
																																																										num2 = 220f;
																																																										font = null;
																																																										num = (nint)vector2;
																																																										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+38]");
																																																										inputField = (InputField)0;
																																																										if (!flag61)
																																																										{
																																																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+38]");
																																																											((Text)0).lineSpacing = 1.3f;
																																																											_003C_003Ec__DisplayClass13_0 obj16 = _003C_003E8__1;
																																																											bool flag62 = _003C_003E8__1 == null;
																																																											text3 = "";
																																																											vector = vector2;
																																																											num2 = 1.3f;
																																																											font = null;
																																																											num = (nint)vector2;
																																																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+38]");
																																																											inputField = (InputField)0;
																																																											if (!flag62)
																																																											{
																																																												bool flag63 = (object)obj16.check == null;
																																																												text3 = "";
																																																												vector = vector2;
																																																												num2 = 1.3f;
																																																												font = null;
																																																												num = (nint)vector2;
																																																												inputField = (InputField)(object)obj16.check;
																																																												if (!flag63)
																																																												{
																																																													RectTransform rectTransform14 = obj16.check.rectTransform;
																																																													string text14 = UIText.Get("ui.name.yes");
																																																													Button button2 = NewButton("Yes", rectTransform14, this.font, text14);
																																																													bool flag64 = (object)button2 == null;
																																																													text3 = text14;
																																																													vector = vector2;
																																																													num2 = 1.3f;
																																																													font = this.font;
																																																													num = (nint)rectTransform14;
																																																													inputField = (InputField)(object)"Yes";
																																																													if (!flag64)
																																																													{
																																																														Transform transform3 = button2.transform;
																																																														bool flag65 = (object)transform3 == null;
																																																														text3 = text14;
																																																														vector = vector2;
																																																														num2 = 1.3f;
																																																														font = this.font;
																																																														num = (nint)typeof(RectTransform);
																																																														inputField = (InputField)(object)button2;
																																																														if (!flag65)
																																																														{
																																																															bool flag66 = (object)transform3.GetType() != typeof(RectTransform);
																																																															Transform transform4 = null;
																																																															if (!flag66)
																																																															{
																																																																transform4 = transform3;
																																																															}
																																																															bool flag67 = (object)transform4 == null;
																																																															text3 = text14;
																																																															vector = vector2;
																																																															num2 = 1.3f;
																																																															font = this.font;
																																																															num5 = (nint)typeof(RectTransform);
																																																															if (flag67)
																																																															{
																																																																goto IL_2790;
																																																															}
																																																															((RectTransform)transform4).pivot = vector2;
																																																															((RectTransform)transform4).anchorMax = vector2;
																																																															((RectTransform)transform4).anchorMin = vector2;
																																																															((RectTransform)transform4).anchoredPosition = vector2;
																																																															((RectTransform)transform4).sizeDelta = vector2;
																																																															inputField = (InputField)(object)_003C_003E8__1;
																																																															bool flag68 = _003C_003E8__1 == null;
																																																															text3 = text14;
																																																															vector = vector2;
																																																															num2 = 1.3f;
																																																															font = null;
																																																															num = (nint)vector2;
																																																															if (!flag68)
																																																															{
																																																																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																																bool flag69 = (nint)0 == 0;
																																																																text3 = text14;
																																																																vector = vector2;
																																																																num2 = 1.3f;
																																																																font = null;
																																																																num = (nint)vector2;
																																																																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																																inputField = (InputField)0;
																																																																if (!flag69)
																																																																{
																																																																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																																	RectTransform rectTransform15 = ((Graphic)0).rectTransform;
																																																																	string text15 = UIText.Get("ui.name.no");
																																																																	Button button3 = NewButton("No", rectTransform15, this.font, text15);
																																																																	bool flag70 = (object)button3 == null;
																																																																	text3 = text15;
																																																																	vector = vector2;
																																																																	num2 = 1.3f;
																																																																	font = this.font;
																																																																	num = (nint)rectTransform15;
																																																																	inputField = (InputField)(object)"No";
																																																																	if (!flag70)
																																																																	{
																																																																		Transform transform5 = button3.transform;
																																																																		bool flag71 = (object)transform5 == null;
																																																																		text3 = text15;
																																																																		vector = vector2;
																																																																		num2 = 1.3f;
																																																																		font = this.font;
																																																																		num = (nint)typeof(RectTransform);
																																																																		inputField = (InputField)(object)button3;
																																																																		if (!flag71)
																																																																		{
																																																																			bool flag72 = (object)transform5.GetType() != typeof(RectTransform);
																																																																			Transform transform6 = null;
																																																																			if (!flag72)
																																																																			{
																																																																				transform6 = transform5;
																																																																			}
																																																																			bool flag73 = (object)transform6 == null;
																																																																			text3 = text15;
																																																																			vector = vector2;
																																																																			num2 = 1.3f;
																																																																			font = this.font;
																																																																			num5 = (nint)typeof(RectTransform);
																																																																			IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform5;
																																																																			if (flag73)
																																																																			{
																																																																				goto IL_27a0;
																																																																			}
																																																																			((RectTransform)transform6).pivot = vector2;
																																																																			((RectTransform)transform6).anchorMax = vector2;
																																																																			((RectTransform)transform6).anchorMin = vector2;
																																																																			((RectTransform)transform6).anchoredPosition = vector2;
																																																																			((RectTransform)transform6).sizeDelta = vector2;
																																																																			inputField = (InputField)(object)_003C_003E8__1;
																																																																			bool flag74 = _003C_003E8__1 == null;
																																																																			text3 = text15;
																																																																			vector = vector2;
																																																																			num2 = 1.3f;
																																																																			font = null;
																																																																			num = (nint)vector2;
																																																																			if (!flag74)
																																																																			{
																																																																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																																				bool flag75 = (nint)0 == 0;
																																																																				text3 = text15;
																																																																				vector = vector2;
																																																																				num2 = 1.3f;
																																																																				font = null;
																																																																				num = (nint)vector2;
																																																																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																																				inputField = (InputField)0;
																																																																				if (!flag75)
																																																																				{
																																																																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																																					GameObject gameObject3 = ((Component)0).gameObject;
																																																																					bool flag76 = (object)gameObject3 == null;
																																																																					text3 = text15;
																																																																					vector = vector2;
																																																																					num2 = 1.3f;
																																																																					font = null;
																																																																					num = unchecked((nint)null);
																																																																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v556 @ rcx_v10 (UnityEngine.UI.InputField)+40]");
																																																																					inputField = (InputField)0;
																																																																					if (!flag76)
																																																																					{
																																																																						gameObject3.SetActive(value: false);
																																																																						inputField = (InputField)(object)_003C_003E8__1;
																																																																						bool flag77 = _003C_003E8__1 == null;
																																																																						text3 = text15;
																																																																						vector = vector2;
																																																																						num2 = 1.3f;
																																																																						font = null;
																																																																						num = unchecked((nint)null);
																																																																						if (!flag77)
																																																																						{
																																																																							inputField = (InputField)(inputField + 48);
																																																																							_003C_003Ec__DisplayClass13_0 obj17 = _003C_003E8__1;
																																																																							bool flag78 = _003C_003E8__1 == null;
																																																																							text3 = text15;
																																																																							vector = vector2;
																																																																							num2 = 1.3f;
																																																																							font = null;
																																																																							num = unchecked((nint)"");
																																																																							if (!flag78)
																																																																							{
																																																																								inputField = obj17.input;
																																																																								bool flag79 = (object)obj17.input == null;
																																																																								text3 = text15;
																																																																								vector = vector2;
																																																																								num2 = 1.3f;
																																																																								font = null;
																																																																								num = unchecked((nint)"");
																																																																								if (!flag79)
																																																																								{
																																																																									UnityAction<string> unityAction = Refresh;
																																																																									bool flag80 = ((InputField)(object)unityAction).m_OnValueChanged == null;
																																																																									text3 = null;
																																																																									vector = vector2;
																																																																									num2 = 1.3f;
																																																																									font = (Font)0;
																																																																									num = (nint)_003C_003E8__1;
																																																																									inputField = (InputField)(object)unityAction;
																																																																									if (!flag80)
																																																																									{
																																																																										((InputField)(object)unityAction).m_OnValueChanged.AddListener(unityAction);
																																																																										_003C_003Ec__DisplayClass13_0 obj18 = _003C_003E8__1;
																																																																										bool flag81 = _003C_003E8__1 == null;
																																																																										text3 = null;
																																																																										vector = vector2;
																																																																										num2 = 1.3f;
																																																																										font = (Font)0;
																																																																										num = (nint)unityAction;
																																																																										inputField = (InputField)(object)((InputField)(object)unityAction).m_OnValueChanged;
																																																																										if (!flag81)
																																																																										{
																																																																											inputField = obj18.input;
																																																																											bool flag82 = (object)obj18.input == null;
																																																																											text3 = null;
																																																																											vector = vector2;
																																																																											num2 = 1.3f;
																																																																											font = (Font)0;
																																																																											num = (nint)unityAction;
																																																																											if (!flag82)
																																																																											{
																																																																												UnityAction<string> unityAction2 = (string _) =>
																																																																												{
																																																																													if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter))
																																																																													{
																																																																														Submit();
																																																																													}
																																																																												};
																																																																												bool flag83 = ((InputField)(object)unityAction2).m_OnDidEndEdit == null;
																																																																												text3 = null;
																																																																												vector = vector2;
																																																																												num2 = 1.3f;
																																																																												font = (Font)0;
																																																																												num = (nint)_003C_003E8__1;
																																																																												inputField = (InputField)(object)unityAction2;
																																																																												if (!flag83)
																																																																												{
																																																																													((InputField)(object)unityAction2).m_OnDidEndEdit.AddListener(unityAction2);
																																																																													_003C_003Ec__DisplayClass13_0 obj19 = _003C_003E8__1;
																																																																													bool flag84 = _003C_003E8__1 == null;
																																																																													text3 = null;
																																																																													vector = vector2;
																																																																													num2 = 1.3f;
																																																																													font = (Font)0;
																																																																													num = (nint)unityAction2;
																																																																													inputField = (InputField)(object)((InputField)(object)unityAction2).m_OnDidEndEdit;
																																																																													if (!flag84)
																																																																													{
																																																																														inputField = (InputField)(object)obj19.ok;
																																																																														bool flag85 = (object)obj19.ok == null;
																																																																														text3 = null;
																																																																														vector = vector2;
																																																																														num2 = 1.3f;
																																																																														font = (Font)0;
																																																																														num = (nint)unityAction2;
																																																																														if (!flag85)
																																																																														{
																																																																															UnityAction unityAction3 = Submit;
																																																																															bool flag86 = ((InputField)(object)unityAction3).m_Keyboard == null;
																																																																															text3 = null;
																																																																															vector = vector2;
																																																																															num2 = 1.3f;
																																																																															font = (Font)0;
																																																																															num = (nint)_003C_003E8__1;
																																																																															inputField = (InputField)(object)unityAction3;
																																																																															if (!flag86)
																																																																															{
																																																																																((UnityEvent)(object)((InputField)(object)unityAction3).m_Keyboard).AddListener(unityAction3);
																																																																																UnityAction unityAction4 = () =>
																																																																																{
																																																																																	GameObject gameObject5 = _003C_003E8__1.check.gameObject;
																																																																																	gameObject5.SetActive(value: false);
																																																																																	_003C_003E8__1.input.ActivateInputField();
																																																																																};
																																																																																bool flag87 = button3.onClick == null;
																																																																																text3 = null;
																																																																																vector = vector2;
																																																																																num2 = 1.3f;
																																																																																font = (Font)0;
																																																																																num = (nint)_003C_003E8__1;
																																																																																inputField = (InputField)(object)unityAction4;
																																																																																if (!flag87)
																																																																																{
																																																																																	button3.onClick.AddListener(unityAction4);
																																																																																	UnityAction unityAction5 = () =>
																																																																																	{
																																																																																		if (DataManager.instance != null)
																																																																																		{
																																																																																			DataManager instance = DataManager.instance;
																																																																																			PlayerData nowPlayer = instance.nowPlayer;
																																																																																			if (instance.nowPlayer != null)
																																																																																			{
																																																																																				nowPlayer.playerName = _003C_003E8__1.pending;
																																																																																			}
																																																																																		}
																																																																																		_003C_003E8__1.done = true;
																																																																																	};
																																																																																	bool flag88 = button2.onClick == null;
																																																																																	text3 = null;
																																																																																	vector = vector2;
																																																																																	num2 = 1.3f;
																																																																																	font = (Font)0;
																																																																																	num = (nint)_003C_003E8__1;
																																																																																	inputField = (InputField)(object)unityAction5;
																																																																																	if (!flag88)
																																																																																	{
																																																																																		button2.onClick.AddListener(unityAction5);
																																																																																		bool flag89 = _003C_003E8__1 == null;
																																																																																		text3 = null;
																																																																																		vector = vector2;
																																																																																		num2 = 1.3f;
																																																																																		font = null;
																																																																																		num = (nint)unityAction5;
																																																																																		inputField = (InputField)(object)_003C_003E8__1;
																																																																																		if (!flag89)
																																																																																		{
																																																																																			Refresh("");
																																																																																			_003C_003E2__current = null;
																																																																																			_003C_003E1__state = 1;
																																																																																			return true;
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
				IL_2655:
				throw new NullReferenceException();
				IL_2781:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				bool result = default;
				return result;
				IL_27a0:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				goto IL_2790;
				IL_0197:
				return false;
				IL_2790:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				goto IL_2781;
				IL_00de:
				_003C_003Ec__DisplayClass13_0 obj20 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj20.done)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						return true;
					}
					bool flag90 = (object)_003Croot_003E5__2 == null;
					inputField = (InputField)(object)_003Croot_003E5__2;
					if (!flag90)
					{
						GameObject gameObject4 = _003Croot_003E5__2.gameObject;
						UnityEngine.Object.Destroy(gameObject4);
						goto IL_0197;
					}
				}
				goto IL_2655;
				unsafe void Refresh(string value)
				{
					//IL_0125: Expected I, but got Obj
					//IL_0143: Expected Obj, but got I
					//IL_0151: Expected I, but got Obj
					//IL_0266: Expected I, but got Obj
					//IL_0192: Expected I, but got Obj
					//IL_027c: Expected I, but got Obj
					//IL_028c: Expected Obj, but got I
					//IL_02b8: Expected I4, but got Obj
					//IL_0483: Expected I4, but got Obj
					//IL_01a8: Expected I, but got Obj
					//IL_01b8: Expected Obj, but got I
					//IL_01e4: Expected I4, but got Obj
					//IL_02d6: Expected Obj, but got I
					//IL_030b: Expected I4, but got Obj
					//IL_0326: Expected I, but got Obj
					//IL_0343: Expected Obj, but got Ref
					//IL_0202: Expected Obj, but got I
					//IL_0237: Expected I4, but got Obj
					//IL_0380: Expected I, but got Obj
					string text16 = Clean(value);
					bool flag91 = text16 == null;
					bool flag92 = false;
					string text17 = value;
					nint num11;
					nint num9;
					if (!flag91)
					{
						bool flag93 = (object)CS_0024_003C_003E8__locals27.ok == null;
						flag92 = false;
						text17 = value;
						if (!flag93)
						{
							int num7 = text16.Length ^ text16.Length;
							int num8 = text16.Length & num7;
							bool flag94 = num8 < 0;
							bool flag95 = text16.Length < 0;
							bool flag96 = text16.Length == 0;
							bool flag97 = flag95 == flag94;
							bool flag98 = !flag96;
							flag92 = flag98 & flag97;
							CS_0024_003C_003E8__locals27.ok.interactable = flag92;
							text17 = (string)(object)CS_0024_003C_003E8__locals27.ok;
							bool flag99 = (object)CS_0024_003C_003E8__locals27.ok == null;
							num9 = unchecked((nint)null);
							if (!flag99)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rbx_v2 (System.String)+E0]");
								text17 = (string)0;
								nint num10 = (nint)typeof(Image);
								if (text16.Length > 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rbx_v2 (System.String)+E0]");
									bool flag100 = (nint)0 == 0;
									num11 = unchecked((nint)null);
									if (flag100)
									{
										goto IL_0436;
									}
									num9 = (nint)text17;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ rdx_v7 (Il2CppClass<UnityEngine.UI.Image>)+130]");
									object obj21 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v260 @ r8_v1 (Il2CppMethodInfo)+130]");
									nint num12 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ rdx_v7 (Il2CppClass<UnityEngine.UI.Image>)+130]");
									bool flag101 = num12 < 0;
									flag92 = (byte)(int)typeof(Image) != 0;
									if (!flag101)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v260 @ r8_v1 (Il2CppMethodInfo)+C8]");
										object obj22 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v186 @ rax_v34+FFFFFFF8+v185 @ rax_v33*8]");
										bool flag102 = 0 != (nint)typeof(Image);
										num11 = num9;
										flag92 = (byte)(int)typeof(Image) != 0;
										if (!flag102)
										{
											goto IL_0436;
										}
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								}
								else
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rbx_v2 (System.String)+E0]");
									bool flag103 = (nint)0 == 0;
									num11 = unchecked((nint)null);
									if (flag103)
									{
										goto IL_044f;
									}
									num9 = (nint)text17;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ rdx_v7 (Il2CppClass<UnityEngine.UI.Image>)+130]");
									object obj23 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v260 @ r8_v1 (Il2CppMethodInfo)+130]");
									nint num13 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ rdx_v7 (Il2CppClass<UnityEngine.UI.Image>)+130]");
									bool flag104 = num13 < 0;
									flag92 = (byte)(int)typeof(Image) != 0;
									if (!flag104)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v260 @ r8_v1 (Il2CppMethodInfo)+C8]");
										object obj24 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v266 @ rax_v26+FFFFFFF8+v265 @ rax_v25*8]");
										bool flag105 = 0 != (nint)typeof(Image);
										num11 = num9;
										flag92 = (byte)(int)typeof(Image) != 0;
										if (!flag105)
										{
											goto IL_044f;
										}
									}
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								return;
							}
						}
					}
					goto IL_0415;
					IL_045e:
					bool flag106 = text17 == null;
					num9 = num11;
					flag92 = (byte)(int)typeof(Image) != 0;
					if (!flag106)
					{
						nint num14 = (nint)text17;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v420 @ r8_v6 (Il2CppClass<System.String>)+2B0]");
						num9 = 0;
						object obj25 = default;
						DateTime dateTime = ((IConvertible)text17).ToDateTime((IFormatProvider)(&obj25));
						Text text18 = CS_0024_003C_003E8__locals27.error;
						bool flag107 = (object)CS_0024_003C_003E8__locals27.error == null;
						flag92 = (byte)(&obj25) != 0;
						if (!flag107)
						{
							nint num15 = (nint)text18;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v423 @ rdx_v9 (Il2CppClass<UnityEngine.UI.Text>)+5E0]");
							flag92 = false;
							string text19 = CS_0024_003C_003E8__locals27.error.text;
							if (text19 != null)
							{
								if (text19.Length <= 0)
								{
									return;
								}
								if ((object)CS_0024_003C_003E8__locals27.error != null)
								{
									CS_0024_003C_003E8__locals27.error.text = "";
									return;
								}
							}
						}
					}
					goto IL_0415;
					IL_0415:
					throw new NullReferenceException();
					IL_044f:
					Color buttonOff = ButtonOff;
					goto IL_045e;
					IL_0436:
					buttonOff = ButtonOn;
					goto IL_045e;
				}
				void Submit()
				{
					//IL_038d: Expected Obj, but got I
					//IL_0392: Expected I, but got Obj
					//IL_0324: Expected Obj, but got I
					//IL_0093: Expected Obj, but got I4
					//IL_009c: Expected Obj, but got I4
					//IL_00aa: Expected I, but got Obj
					//IL_02ca: Expected I, but got Obj
					//IL_02da: Expected Obj, but got I
					//IL_02fc: Expected Obj, but got I4
					//IL_00d0: Expected Obj, but got I4
					//IL_00de: Expected I, but got Obj
					//IL_0171: Expected Obj, but got I4
					//IL_00f4: Expected I, but got Obj
					//IL_0104: Expected Obj, but got I
					//IL_0125: Expected I, but got Obj
					//IL_012e: Expected Obj, but got I4
					//IL_013e: Expected Obj, but got I
					//IL_0146: Expected I, but got Obj
					//IL_01c2: Expected Obj, but got I4
					//IL_01d3: Expected I, but got Obj
					//IL_01e9: Expected I, but got Obj
					//IL_01f9: Expected Obj, but got I
					//IL_022b: Expected I, but got Obj
					//IL_0266: Expected I, but got Obj
					InputField inputField4 = CS_0024_003C_003E8__locals27.input;
					bool flag91 = (object)CS_0024_003C_003E8__locals27.input == null;
					IntPtr intPtr = default;
					object[] array2 = (object[])(nint)intPtr;
					nint num7 = (nint)CS_0024_003C_003E8__locals27;
					if (!flag91)
					{
						string text16 = Clean(inputField4.m_Text);
						string text17 = Problem(text16, CS_0024_003C_003E8__locals27.language);
						object obj22;
						if (text17 != null)
						{
							object[] array3 = new object[1];
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							IntPtr intPtr2 = default;
							if (intPtr2 != (IntPtr)0)
							{
								nint num8 = (nint)array3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v399 @ rdx_v18 (Il2CppClass<System.Object[]>)+40]");
								object[] array4 = (object[])0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj21 = default;
								bool flag92 = obj21 == null;
								obj22 = 0;
								nint num9 = intPtr2;
								if (flag92)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj23 = default;
									throw obj23;
								}
							}
							array3[0] = (nint)intPtr2;
							string text18 = UIText.Format(text17, array3);
							CS_0024_003C_003E8__locals27.error.text = text18;
							CS_0024_003C_003E8__locals27.input.ActivateInputField();
							return;
						}
						CS_0024_003C_003E8__locals27.pending = text16;
						Text text19 = CS_0024_003C_003E8__locals27.checkText;
						object[] array5 = new object[1];
						bool flag93 = array5 == null;
						obj22 = 0;
						array2 = (object[])1;
						num7 = (nint)typeof(object[]);
						if (!flag93)
						{
							bool flag94 = text16 == null;
							object[] array4 = (object[])1;
							nint num9 = (nint)typeof(object[]);
							if (!flag94)
							{
								nint num10 = (nint)array5;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ rdx_v29 (Il2CppClass<System.Object[]>)+40]");
								array4 = (object[])0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj24 = default;
								bool flag95 = obj24 == null;
								num9 = (nint)text16;
								obj22 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ rdx_v29 (Il2CppClass<System.Object[]>)+40]");
								array2 = (object[])0;
								num7 = (nint)text16;
								if (flag95)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									IntPtr intPtr3 = default;
									throw intPtr3;
								}
							}
							bool flag96 = array5.Length <= 0;
							obj22 = 0;
							if (flag96)
							{
								throw new IndexOutOfRangeException();
							}
							array5[0] = text16;
							string text20 = UIText.Format("ui.name.check", array5);
							bool flag97 = (object)CS_0024_003C_003E8__locals27.checkText == null;
							obj22 = 0;
							array2 = array5;
							num7 = unchecked((nint)"ui.name.check");
							if (!flag97)
							{
								nint num11 = (nint)text19;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v477 @ r8_v13 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
								obj22 = 0;
								CS_0024_003C_003E8__locals27.checkText.text = text20;
								bool flag98 = (object)CS_0024_003C_003E8__locals27.check == null;
								array2 = (object[])(object)text20;
								num7 = (nint)CS_0024_003C_003E8__locals27.check;
								if (!flag98)
								{
									GameObject gameObject5 = CS_0024_003C_003E8__locals27.check.gameObject;
									bool flag99 = (object)gameObject5 == null;
									array2 = null;
									num7 = (nint)CS_0024_003C_003E8__locals27.check;
									if (!flag99)
									{
										gameObject5.SetActive(value: true);
										return;
									}
								}
							}
						}
					}
					throw new NullReferenceException();
				}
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

		private static readonly int[] MaxLengthByLanguage = new int[5] { 7, 12, 5, 6, 6 };

		private static readonly Color Panel;

		private static readonly Color Edge;

		private static readonly Color Dim;

		private static readonly Color Warn;

		private static readonly Color ErrorColor;

		private static readonly Color ButtonOn;

		private static readonly Color ButtonOff;

		public static bool Needed
		{
			get
			{
				//IL_008c: Expected I4, but got Obj
				if (DataManager.instance != null)
				{
					DataManager instance = DataManager.instance;
					if ((object)DataManager.instance == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer != null)
					{
						return string.IsNullOrEmpty(nowPlayer.playerName);
					}
				}
				return false;
			}
		}

		public static string Current
		{
			get
			{
				if (DataManager.instance != null)
				{
					DataManager instance = DataManager.instance;
					if ((object)DataManager.instance == null)
					{
						return (string)(object)new NullReferenceException();
					}
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer != null && nowPlayer.playerName != null)
					{
						return nowPlayer.playerName;
					}
				}
				return "";
			}
		}

		public static int MaxLengthFor(int language)
		{
			//IL_00c4: Expected I4, but got Obj
			int[] maxLengthByLanguage = MaxLengthByLanguage;
			int num2;
			if (language >= 0)
			{
				int num = maxLengthByLanguage.Length - 1;
				bool flag = language <= num;
				num2 = language;
				if (!flag)
				{
					num2 = num;
				}
			}
			else
			{
				num2 = 0;
			}
			if (num2 < maxLengthByLanguage.Length)
			{
				return maxLengthByLanguage[num2];
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (int)ex;
		}

		[IteratorStateMachine(typeof(_003CRun_003Ed__13))]
		public static IEnumerator Run(RectTransform parent, Font font)
		{
			_003CRun_003Ed__13 obj = new _003CRun_003Ed__13(0);
			obj._003C_003E1__state = 0;
			obj.parent = parent;
			obj.font = font;
			return obj;
		}

		public static string Clean(string value)
		{
			//IL_0068: Expected Obj, but got I4
			//IL_01d4: Expected I, but got Obj
			//IL_01e4: Expected Obj, but got I
			//IL_01f4: Expected Obj, but got I
			//IL_0141: Expected Obj, but got I4
			//IL_0122: Expected Obj, but got I4
			//IL_0187: Expected Obj, but got I4
			if (string.IsNullOrEmpty(value))
			{
				goto IL_01fe;
			}
			if (value != null)
			{
				StringBuilder stringBuilder = new StringBuilder(value.Length);
				string text = value.Trim();
				bool flag = text == null;
				int num = 0;
				object obj = 0;
				bool flag2 = false;
				int num2 = 0;
				if (!flag)
				{
					while (num2 < text.Length)
					{
						char c = text[num];
						bool flag3 = char.IsWhiteSpace(c);
						if (!flag3)
						{
							if (stringBuilder != null)
							{
								StringBuilder stringBuilder2 = stringBuilder.Append(c);
								num++;
								obj = 0;
								flag2 = false;
								num2 = num;
								continue;
							}
							goto IL_0204;
						}
						obj = 0;
						if (!flag2)
						{
							if (stringBuilder == null)
							{
								goto IL_0204;
							}
							StringBuilder stringBuilder3 = stringBuilder.Append(' ');
							obj = 0;
						}
						num++;
						flag2 = flag3;
						num2 = num;
					}
					if (stringBuilder != null)
					{
						nint num3 = (nint)stringBuilder;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v256 @ rdx_v6 (Il2CppClass<System.Text.StringBuilder>)+168]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v256 @ rdx_v6 (Il2CppClass<System.Text.StringBuilder>)+170]");
						object obj3 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v179 @ rax_v10 (should have been resolved before IL gen)");
						goto IL_01fe;
					}
				}
			}
			goto IL_0204;
			IL_0204:
			return (string)(object)new NullReferenceException();
			IL_01fe:
			return "";
		}

		public static string Problem(string name, int language)
		{
			//IL_021e: Expected Obj, but got I4
			//IL_00b3: Expected Obj, but got I4
			//IL_00e6: Expected Obj, but got I4
			//IL_0114: Expected Obj, but got I4
			if (!string.IsNullOrEmpty(name))
			{
				if (name != null)
				{
					int num = MaxLengthFor(language);
					if (name.Length <= num)
					{
						for (int i = 0; i < name.Length; i++)
						{
							char c = name[i];
							object obj = c - 65;
							if ((nint)obj <= 57)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"bt rcx,rax\"");
								if ((nint)obj < 57)
								{
									continue;
								}
							}
							object obj2 = 21504 + c;
							if ((nint)obj2 <= 11171)
							{
								continue;
							}
							object obj3 = c - 12353;
							if ((nint)obj3 <= 85)
							{
								continue;
							}
							object obj4 = c - 12449;
							if ((nint)obj4 <= 89 || c == 'ー')
							{
								continue;
							}
							if (c < '一')
							{
								if (c == '々')
								{
									continue;
								}
							}
							else if (c <= '鿿')
							{
								continue;
							}
							return "ui.name.err.chars";
						}
						return null;
					}
					return "ui.name.err.long";
				}
				return (string)(object)new NullReferenceException();
			}
			return "ui.name.err.empty";
		}

		public static bool Allowed(char c)
		{
			//IL_0122: Expected Obj, but got I4
			//IL_003a: Expected Obj, but got I4
			//IL_014d: Expected Obj, but got I4
			//IL_006d: Expected Obj, but got I4
			//IL_00fa: Expected Obj, but got I4
			object obj = c - 65;
			if ((nint)obj <= 57)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"bt rcx,rax\"");
				if ((nint)obj < 57)
				{
					goto IL_010e;
				}
			}
			object obj2 = 21504 + c;
			if ((nint)obj2 > 11171)
			{
				object obj3 = c - 12353;
				if ((nint)obj3 > 85)
				{
					object obj4 = c - 12449;
					if ((nint)obj4 > 89 && c != 'ー' && (c < '一' || c > '鿿'))
					{
						object obj5 = c - 12293;
						return obj5 == null;
					}
				}
			}
			goto IL_010e;
			IL_010e:
			return true;
		}

		private static bool IsKana(char c)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_003c: Expected Obj, but got I4
			//IL_006a: Expected Obj, but got I4
			object obj = c - 12353;
			if ((nint)obj > 85)
			{
				object obj2 = c - 12449;
				if ((nint)obj2 > 89)
				{
					object obj3 = c - 12540;
					return obj3 == null;
				}
			}
			return true;
		}

		private static bool IsHan(char c)
		{
			//IL_0043: Expected Obj, but got I4
			if (c < '一')
			{
				return false;
			}
			bool flag = c < '鿿';
			object obj = c - 40959;
			bool flag2 = obj == null;
			return flag | flag2;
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
			//IL_0184: Expected VT, but got Obj
			//IL_01b6: Expected I, but got Obj
			//IL_01bf: Expected Obj, but got I4
			//IL_01cc: Expected VT, but got Obj
			//IL_020d: Expected I, but got Obj
			//IL_0216: Expected Obj, but got I4
			//IL_022c: Expected VT, but got Obj
			//IL_02e9: Expected I, but got Obj
			//IL_02f2: Expected Obj, but got I4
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v158 @ rdx_v17 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v158 @ rdx_v17 (Il2CppClass<System.Type[]>)+40]");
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
					goto IL_0316;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)parent == null;
				nint num2 = (nint)array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					GameObject gameObject2 = parent.gameObject;
					bool flag5 = (object)gameObject2 == null;
					num2 = (nint)array;
					obj3 = 0;
					text = null;
					runtimeTypeHandle = (RuntimeTypeHandle)parent;
					if (!flag5)
					{
						int layer = gameObject2.layer;
						bool flag6 = (object)gameObject == null;
						num2 = (nint)array;
						obj3 = 0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
						if (!flag6)
						{
							gameObject.layer = layer;
							Transform transform = gameObject.transform;
							bool flag7 = (object)transform == null;
							num2 = unchecked((nint)null);
							obj3 = 0;
							text = (string)(object)typeof(RectTransform);
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag7)
							{
								bool flag8 = (object)transform.GetType() != typeof(RectTransform);
								Transform transform2 = null;
								if (!flag8)
								{
									transform2 = transform;
								}
								bool flag9 = (object)transform2 == null;
								num2 = unchecked((nint)null);
								obj3 = 0;
								text2 = (string)(object)typeof(RectTransform);
								IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
								if (!flag9)
								{
									transform2.SetParent(parent, worldPositionStays: false);
									return (RectTransform)transform2;
								}
								goto IL_0316;
							}
						}
					}
				}
			}
			throw new NullReferenceException();
			IL_0316:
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
						return image;
					}
				}
			}
			return (Image)(object)new NullReferenceException();
		}

		private unsafe static Text NewText(string name, Transform parent, Font font, string value, int size, Color color)
		{
			//IL_00b3: Expected VT, but got Ref
			RectTransform rectTransform = NewRect(name, parent);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if ((object)text != null)
					{
						text.font = font;
						int fontSize = default;
						text.fontSize = fontSize;
						object obj = default;
						text.color = (Color)(&obj);
						text.text = value;
						text.alignment = TextAnchor.MiddleCenter;
						text.horizontalOverflow = HorizontalWrapMode.Overflow;
						text.verticalOverflow = VerticalWrapMode.Overflow;
						text.raycastTarget = false;
						return text;
					}
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		private unsafe static Button NewButton(string name, Transform parent, Font font, string label)
		{
			//IL_0112: Expected VT, but got Ref
			//IL_0078: Expected VT, but got Ref
			object obj = default;
			Image image = NewImage(name, parent, (Color)(&obj));
			if ((object)image != null)
			{
				GameObject gameObject = image.gameObject;
				if ((object)gameObject != null)
				{
					Button button = gameObject.AddComponent<Button>();
					if ((object)button != null)
					{
						button.targetGraphic = image;
						object obj2 = default;
						button.colors = (ColorBlock)(&obj2);
						RectTransform rectTransform = image.rectTransform;
						int size = default;
						Color color = default;
						Text text = NewText("Label", rectTransform, font, label, size, color);
						if ((object)text != null)
						{
							RectTransform rectTransform2 = text.rectTransform;
							Stretch(rectTransform2);
							return button;
						}
					}
				}
			}
			return (Button)(object)new NullReferenceException();
		}

		private static void Stretch(RectTransform rt, float inset = 0f)
		{
			Vector2 vector = default;
			rt.anchorMin = vector;
			rt.anchorMax = vector;
			rt.offsetMin = vector;
			rt.offsetMax = vector;
		}

		private static void Place(RectTransform rt, float x, float y, float w, float h)
		{
			Vector2 vector = default;
			rt.pivot = vector;
			rt.anchorMax = vector;
			rt.anchorMin = vector;
			rt.anchoredPosition = vector;
			rt.sizeDelta = vector;
		}

		static PlayerNameEntry()
		{
			//IL_0016: Expected VT, but got I
			//IL_0027: Expected VT, but got I
			//IL_0038: Expected VT, but got I
			//IL_0049: Expected VT, but got I
			//IL_005a: Expected VT, but got I
			//IL_006b: Expected VT, but got I
			//IL_007c: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45340]");
			Panel = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45020]");
			Edge = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45380]");
			Dim = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45370]");
			Warn = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45360]");
			ErrorColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F453B0]");
			ButtonOn = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45350]");
			ButtonOff = (Color)0;
		}
	}
}
