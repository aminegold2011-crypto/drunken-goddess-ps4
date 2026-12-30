using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class HintTooltip : MonoBehaviour
	{
		private const int SortingOrder = 20;

		private const int FontSize = 26;

		private const float PadX = 18f;

		private const float PadY = 10f;

		private static readonly Vector2 CursorOffset;

		private static readonly Color Bg;

		private static readonly Color Ink;

		private static HintTooltip _instance;

		private RectTransform _canvasRt;

		private RectTransform _box;

		private Text _text;

		private static Sprite _rounded;

		public static void Show(string message)
		{
			if (!string.IsNullOrEmpty(message))
			{
				if (_instance == null)
				{
					Create();
				}
				HintTooltip instance = _instance;
				Font font;
				if (DataManager.instance != null)
				{
					font = DataManager.instance.GetCurrentFont();
				}
				else
				{
					HintTooltip instance2 = _instance;
					font = instance2._text.font;
				}
				instance._text.font = font;
				HintTooltip instance3 = _instance;
				instance3._text.text = message;
				HintTooltip instance4 = _instance;
				float preferredWidth = instance4._text.preferredWidth;
				HintTooltip instance5 = _instance;
				float preferredHeight = instance5._text.preferredHeight;
				Vector2 sizeDelta = default;
				instance4._box.sizeDelta = sizeDelta;
				GameObject gameObject = _instance.gameObject;
				gameObject.SetActive(value: true);
				_instance.Follow();
			}
		}

		public static void Hide()
		{
			if (_instance != null)
			{
				GameObject gameObject = _instance.gameObject;
				gameObject.SetActive(value: false);
			}
		}

		private void Update()
		{
			Follow();
		}

		private void Follow()
		{
			//IL_0076: Expected I, but got Obj
			//IL_010e: Expected Obj, but got VT
			//IL_011e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0123: Expected Obj, but got Unknown
			//IL_012b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0130: Expected Obj, but got Unknown
			//IL_014c: Invalid comparison between Obj and F4
			//IL_0205: Invalid comparison between VT and Obj
			//IL_024c: Invalid comparison between F4 and Obj
			//IL_01c2: Unknown result type (might be due to invalid IL or missing references)
			//IL_01c7: Expected Obj, but got Unknown
			//IL_01d4: Expected Obj, but got VT
			//IL_0171: Expected Obj, but got VT
			//IL_0179: Unknown result type (might be due to invalid IL or missing references)
			//IL_017e: Expected Obj, but got Unknown
			//IL_008d: Invalid comparison between Obj and F4
			//IL_01a3: Unknown result type (might be due to invalid IL or missing references)
			//IL_01a8: Expected Obj, but got Unknown
			Vector3 mousePosition = Input.mousePosition;
			Vector2 vector = default;
			if (RectTransformUtility.ScreenPointToLocalPointInRectangle(_canvasRt, vector, null, out var localPoint))
			{
				Rect rect = _canvasRt.rect;
				Vector2 sizeDelta = _box.sizeDelta;
				nint num = (nint)typeof(HintTooltip);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v398 @ rcx_v14 (Il2CppClass<WRMY.Lobby.HintTooltip>)+B8]");
				nint num2 = 0;
				object obj = CursorOffset + localPoint;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v297 @ rax_v14 (Il2CppStaticFields<WRMY.Lobby.HintTooltip>)+4]");
				object obj3 = default;
				object obj2 = 0 + obj3;
				object obj4 = obj + sizeDelta;
				float num3 = rect.xMin + (float)vector;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num3))
				{
					object obj5 = localPoint - CursorOffset;
					obj = obj5 - sizeDelta;
				}
				object obj7 = default;
				object obj6 = obj2 - obj7;
				if (vector > obj6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v398 @ rcx_v14 (Il2CppClass<WRMY.Lobby.HintTooltip>)+B8]");
					nint num4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v410 @ rax_v19 (Il2CppStaticFields<WRMY.Lobby.HintTooltip>)+4]");
					object obj8 = obj3 - 0;
					obj2 = obj8 + obj7;
				}
				float num5 = rect.xMin + (float)vector;
				float num6 = num5 - (float)sizeDelta;
				float xMin = rect.xMin;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)xMin) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) || System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num6))
				{
				}
				object obj9 = obj7 + vector;
				object obj10 = vector + vector;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj9) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) || System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj10))
				{
				}
				_box.anchoredPosition = vector;
			}
		}

		private unsafe static void Create()
		{
			//IL_0014: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00b3: Expected Obj, but got I
			//IL_010c: Expected VT, but got Obj
			//IL_014d: Expected I, but got Obj
			//IL_015d: Expected Obj, but got I
			//IL_018e: Expected Obj, but got I
			//IL_0210: Expected Obj, but got I4
			//IL_0254: Expected Obj, but got I4
			//IL_025a: Expected Obj, but got I
			//IL_02b3: Expected Obj, but got I4
			//IL_02b9: Expected Obj, but got I
			//IL_102e: Expected Obj, but got I4
			//IL_106f: Expected Obj, but got I4
			//IL_03dd: Expected VT, but got Obj
			//IL_040f: Expected Obj, but got I4
			//IL_10b9: Expected Obj, but got I4
			//IL_0513: Expected Obj, but got I4
			//IL_045a: Expected I, but got Obj
			//IL_046a: Expected Obj, but got I
			//IL_04b2: Expected Obj, but got I4
			//IL_04c2: Expected Obj, but got I
			//IL_0542: Expected VT, but got Obj
			//IL_063c: Expected Obj, but got I4
			//IL_0583: Expected I, but got Obj
			//IL_0593: Expected Obj, but got I
			//IL_05db: Expected Obj, but got I4
			//IL_05eb: Expected Obj, but got I
			//IL_0682: Expected I, but got Obj
			//IL_06cc: Expected Obj, but got I4
			//IL_06d4: Expected Obj, but got I
			//IL_0721: Expected Obj, but got I4
			//IL_114a: Expected Obj, but got I4
			//IL_0828: Expected Obj, but got I4
			//IL_1197: Expected Obj, but got I4
			//IL_0879: Expected Obj, but got I4
			//IL_08db: Expected Obj, but got I4
			//IL_091f: Expected Obj, but got I4
			//IL_0942: Expected Obj, but got I
			//IL_0957: Expected Obj, but got I
			//IL_0994: Expected Obj, but got I4
			//IL_099c: Expected Obj, but got VT
			//IL_09dd: Expected Obj, but got I4
			//IL_09e5: Expected Obj, but got VT
			//IL_0a4e: Expected Obj, but got I4
			//IL_0a54: Expected Obj, but got I
			//IL_0a98: Expected VT, but got Ref
			//IL_0aa0: Expected I, but got Obj
			//IL_0ab0: Expected Obj, but got I
			//IL_0adb: Expected VT, but got Obj
			//IL_0b05: Expected Obj, but got I4
			//IL_0bef: Expected Obj, but got I4
			//IL_0b50: Expected I, but got Obj
			//IL_0b60: Expected Obj, but got I
			//IL_0b9b: Expected Obj, but got I4
			//IL_0bab: Expected Obj, but got I
			//IL_0c1e: Expected VT, but got Obj
			//IL_0cfe: Expected Obj, but got I4
			//IL_0c5f: Expected I, but got Obj
			//IL_0c6f: Expected Obj, but got I
			//IL_0caa: Expected Obj, but got I4
			//IL_0cba: Expected Obj, but got I
			//IL_0d5f: Expected Obj, but got I4
			//IL_0db4: Expected Obj, but got I4
			//IL_1232: Expected Obj, but got I4
			//IL_1276: Expected I, but got Obj
			//IL_1296: Expected F4, but got I
			//IL_0e85: Expected Obj, but got I
			//IL_0eaf: Expected Obj, but got I4
			//IL_12ff: Expected Obj, but got I4
			//IL_1328: Expected VT, but got Ref
			//IL_0eea: Expected I, but got Obj
			//IL_0efa: Expected Obj, but got I
			//IL_0f2a: Expected Obj, but got I4
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Canvas));
			bool flag = array == null;
			string text = null;
			Transform transform4;
			Transform transform5 = default;
			NullReferenceException ex;
			NullReferenceException ex2;
			Transform typeFromHandle4;
			NullReferenceException typeFromHandle7;
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				string text2 = null;
				Type typeFromHandle2 = typeof(Canvas);
				if (!flag2)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v477 @ rdx_v114 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					typeFromHandle2 = typeFromHandle;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v477 @ rdx_v114 (Il2CppClass<System.Type[]>)+40]");
					string text3 = (string)0;
					Type type = typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type2 = default;
						throw type2;
					}
				}
				if (array.Length > 0)
				{
					array[0] = typeFromHandle;
					Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasScaler));
					bool flag4 = (object)typeFromHandle3 == null;
					text2 = null;
					typeFromHandle2 = typeof(CanvasScaler);
					if (!flag4)
					{
						nint num2 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v767 @ rdx_v112 (Il2CppClass<System.Type[]>)+40]");
						text2 = (string)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj2 = default;
						bool flag5 = obj2 == null;
						typeFromHandle2 = typeFromHandle3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v767 @ rdx_v112 (Il2CppClass<System.Type[]>)+40]");
						string text4 = (string)0;
						Type type3 = typeFromHandle3;
						if (flag5)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type4 = default;
							throw type4;
						}
					}
					if (array.Length > 1)
					{
						array[1] = typeFromHandle3;
						GameObject gameObject = new GameObject("HintTooltip", array);
						bool flag6 = (object)gameObject == null;
						Type[] array2 = array;
						object obj3 = 0;
						text = "HintTooltip";
						if (!flag6)
						{
							Canvas component = gameObject.GetComponent<Canvas>();
							bool flag7 = (object)component == null;
							array2 = array;
							obj3 = 0;
							text = (string)0;
							if (!flag7)
							{
								component.renderMode = RenderMode.ScreenSpaceOverlay;
								component.sortingOrder = 20;
								CanvasScaler component2 = gameObject.GetComponent<CanvasScaler>();
								bool flag8 = (object)component2 == null;
								array2 = null;
								obj3 = 0;
								text = (string)0;
								if (!flag8)
								{
									component2.m_UiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
									Vector2 vector = default;
									component2.referenceResolution = vector;
									component2.m_MatchWidthOrHeight = 0.5f;
									HintTooltip instance = gameObject.AddComponent<HintTooltip>();
									_instance = instance;
									HintTooltip instance2 = _instance;
									Transform transform = gameObject.transform;
									bool flag9 = (object)_instance == null;
									Vector2 vector2 = vector;
									float num3 = 1080f;
									array2 = null;
									obj3 = 0;
									text = null;
									if (!flag9)
									{
										if ((object)transform == null)
										{
											instance2._canvasRt = null;
										}
										else
										{
											bool flag10 = (object)transform.GetType() != typeof(RectTransform);
											Transform transform2 = null;
											if (!flag10)
											{
												transform2 = transform;
											}
											bool flag11 = (object)transform2 == null;
											vector2 = vector;
											num3 = 1080f;
											array2 = null;
											obj3 = 0;
											typeFromHandle4 = (Transform)(object)typeof(RectTransform);
											if (flag11)
											{
												goto IL_1357;
											}
											instance2._canvasRt = (RectTransform)transform2;
											bool flag12 = (object)transform.GetType() != typeof(RectTransform);
											Transform transform3 = null;
											if (!flag12)
											{
												transform3 = transform;
											}
											bool flag13 = (object)transform3 == null;
											vector2 = vector;
											num3 = 1080f;
											array2 = null;
											obj3 = 0;
											transform4 = (Transform)(object)typeof(RectTransform);
											if (flag13)
											{
												goto IL_1362;
											}
										}
										Type[] array3 = new Type[2];
										Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
										bool flag14 = array3 == null;
										vector2 = vector;
										num3 = 1080f;
										array2 = null;
										obj3 = 0;
										text = null;
										if (!flag14)
										{
											bool flag15 = (object)typeFromHandle5 == null;
											text2 = null;
											typeFromHandle2 = typeof(RectTransform);
											Type type5;
											if (!flag15)
											{
												nint num4 = (nint)array3;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1327 @ rdx_v106 (Il2CppClass<System.Type[]>)+40]");
												text2 = (string)0;
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
												object obj4 = default;
												bool flag16 = obj4 == null;
												typeFromHandle2 = typeFromHandle5;
												type5 = typeFromHandle5;
												vector2 = vector;
												num3 = 1080f;
												array2 = null;
												obj3 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1327 @ rdx_v106 (Il2CppClass<System.Type[]>)+40]");
												string text5 = (string)0;
												Type type6 = typeFromHandle5;
												if (flag16)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
													Type type7 = default;
													throw type7;
												}
											}
											bool flag17 = array3.Length <= 0;
											type5 = typeFromHandle5;
											vector2 = vector;
											num3 = 1080f;
											array2 = null;
											obj3 = 0;
											if (!flag17)
											{
												array3[0] = typeFromHandle5;
												Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
												bool flag18 = (object)typeFromHandle6 == null;
												text2 = null;
												typeFromHandle2 = typeof(Image);
												if (!flag18)
												{
													nint num5 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1355 @ rdx_v104 (Il2CppClass<System.Type[]>)+40]");
													text2 = (string)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj5 = default;
													bool flag19 = obj5 == null;
													typeFromHandle2 = typeFromHandle6;
													type5 = typeFromHandle6;
													vector2 = vector;
													num3 = 1080f;
													array2 = null;
													obj3 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1355 @ rdx_v104 (Il2CppClass<System.Type[]>)+40]");
													string text6 = (string)0;
													Type type8 = typeFromHandle6;
													if (flag19)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type9 = default;
														throw type9;
													}
												}
												bool flag20 = array3.Length <= 1;
												type5 = typeFromHandle6;
												vector2 = vector;
												num3 = 1080f;
												array2 = null;
												obj3 = 0;
												if (!flag20)
												{
													array3[1] = typeFromHandle6;
													GameObject gameObject2 = new GameObject("Box", array3);
													nint num6 = (nint)typeof(HintTooltip);
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v239 @ rcx_v63 (Il2CppClass<WRMY.Lobby.HintTooltip>)+B8]");
													nint num7 = 0;
													HintTooltip instance3 = _instance;
													bool flag21 = (object)gameObject2 == null;
													vector2 = vector;
													num3 = 1080f;
													array2 = array3;
													obj3 = 0;
													text = (string)num7;
													if (!flag21)
													{
														transform5 = gameObject2.transform;
														bool flag22 = (object)_instance == null;
														vector2 = vector;
														num3 = 1080f;
														array2 = array3;
														obj3 = 0;
														text = null;
														if (!flag22)
														{
															if ((object)transform5 == null)
															{
																instance3._box = null;
																text = null;
															}
															else
															{
																bool flag23 = (object)transform5.GetType() != typeof(RectTransform);
																Transform transform6 = null;
																if (!flag23)
																{
																	transform6 = transform5;
																}
																bool flag24 = (object)transform6 == null;
																vector2 = vector;
																num3 = 1080f;
																array2 = array3;
																obj3 = 0;
																typeFromHandle7 = (NullReferenceException)(object)typeof(RectTransform);
																if (flag24)
																{
																	goto IL_137a;
																}
																instance3._box = (RectTransform)transform6;
																bool flag25 = (object)transform5.GetType() != typeof(RectTransform);
																text = null;
																if (!flag25)
																{
																	text = (string)(object)transform5;
																}
																bool flag26 = text == null;
																vector2 = vector;
																num3 = 1080f;
																array2 = array3;
																obj3 = 0;
																ex = (NullReferenceException)(object)typeof(RectTransform);
																if (flag26)
																{
																	goto IL_1392;
																}
															}
															HintTooltip instance4 = _instance;
															bool flag27 = (object)_instance == null;
															vector2 = vector;
															num3 = 1080f;
															array2 = array3;
															obj3 = 0;
															if (!flag27)
															{
																Transform parent = gameObject.transform;
																bool flag28 = (object)instance4._box == null;
																vector2 = vector;
																num3 = 1080f;
																array2 = array3;
																obj3 = 0;
																text = null;
																if (!flag28)
																{
																	instance4._box.SetParent(parent, worldPositionStays: false);
																	text = (string)(object)_instance;
																	bool flag29 = (object)_instance == null;
																	vector2 = vector;
																	num3 = 1080f;
																	array2 = null;
																	obj3 = 0;
																	if (!flag29)
																	{
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v635 @ rdx_v3 (System.String)+28]");
																		bool flag30 = (nint)0 == 0;
																		vector2 = vector;
																		num3 = 0.5f;
																		array2 = null;
																		obj3 = 0;
																		if (!flag30)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v635 @ rdx_v3 (System.String)+28]");
																			((RectTransform)0).anchorMax = vector;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v635 @ rdx_v3 (System.String)+28]");
																			((RectTransform)0).anchorMin = vector;
																			HintTooltip instance5 = _instance;
																			bool flag31 = (object)_instance == null;
																			vector2 = vector;
																			num3 = 0.5f;
																			array2 = null;
																			obj3 = 0;
																			text = (string)vector;
																			if (!flag31)
																			{
																				bool flag32 = (object)instance5._box == null;
																				vector2 = vector;
																				num3 = 1f;
																				array2 = null;
																				obj3 = 0;
																				text = (string)vector;
																				if (!flag32)
																				{
																					instance5._box.pivot = vector;
																					Image component3 = gameObject2.GetComponent<Image>();
																					Sprite sprite = Rounded();
																					bool flag33 = (object)component3 == null;
																					vector2 = vector;
																					num3 = 1f;
																					array2 = null;
																					obj3 = 0;
																					text = (string)0;
																					if (!flag33)
																					{
																						component3.sprite = sprite;
																						component3.type = Image.Type.Sliced;
																						vector2 = (Vector2)Bg;
																						Vector2 vector3 = default;
																						component3.color = (Color)(&vector3);
																						nint num8 = (nint)component3;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1450 @ r8_v28 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
																						array2 = (Type[])0;
																						component3.raycastTarget = false;
																						Type[] array4 = new Type[2];
																						Type typeFromHandle8 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																						bool flag34 = array4 == null;
																						num3 = 1f;
																						obj3 = 0;
																						text = null;
																						if (!flag34)
																						{
																							bool flag35 = (object)typeFromHandle8 == null;
																							text2 = null;
																							typeFromHandle2 = typeof(RectTransform);
																							if (!flag35)
																							{
																								nint num9 = (nint)array4;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1468 @ rdx_v98 (Il2CppClass<System.Type[]>)+40]");
																								text2 = (string)0;
																								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																								object obj6 = default;
																								bool flag36 = obj6 == null;
																								typeFromHandle2 = typeFromHandle8;
																								type5 = (Type)(object)gameObject2;
																								num3 = 1f;
																								obj3 = 0;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1468 @ rdx_v98 (Il2CppClass<System.Type[]>)+40]");
																								string text7 = (string)0;
																								Type type10 = typeFromHandle8;
																								if (flag36)
																								{
																									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																									Type type11 = default;
																									throw type11;
																								}
																							}
																							bool flag37 = array4.Length <= 0;
																							type5 = (Type)(object)gameObject2;
																							num3 = 1f;
																							obj3 = 0;
																							if (!flag37)
																							{
																								array4[0] = typeFromHandle8;
																								Type typeFromHandle9 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
																								bool flag38 = (object)typeFromHandle9 == null;
																								text2 = null;
																								typeFromHandle2 = typeof(Text);
																								if (!flag38)
																								{
																									nint num10 = (nint)array4;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1496 @ rdx_v96 (Il2CppClass<System.Type[]>)+40]");
																									text2 = (string)0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																									object obj7 = default;
																									bool flag39 = obj7 == null;
																									typeFromHandle2 = typeFromHandle9;
																									type5 = (Type)(object)gameObject2;
																									num3 = 1f;
																									obj3 = 0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1496 @ rdx_v96 (Il2CppClass<System.Type[]>)+40]");
																									string text8 = (string)0;
																									Type type12 = typeFromHandle9;
																									if (flag39)
																									{
																										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																										object obj8 = default;
																										throw obj8;
																									}
																								}
																								bool flag40 = array4.Length <= 1;
																								type5 = (Type)(object)gameObject2;
																								num3 = 1f;
																								obj3 = 0;
																								if (!flag40)
																								{
																									array4[1] = typeFromHandle9;
																									GameObject gameObject3 = new GameObject("Text", array4);
																									bool flag41 = (object)gameObject3 == null;
																									num3 = 1f;
																									array2 = array4;
																									obj3 = 0;
																									text = "Text";
																									if (!flag41)
																									{
																										Transform transform7 = gameObject3.transform;
																										bool flag42 = (object)transform7 == null;
																										GameObject gameObject4 = gameObject2;
																										num3 = 1f;
																										array2 = array4;
																										obj3 = 0;
																										if (!flag42)
																										{
																											bool flag43 = (object)transform7.GetType() != typeof(RectTransform);
																											Transform transform8 = null;
																											if (!flag43)
																											{
																												transform8 = transform7;
																											}
																											bool flag44 = (object)transform8 == null;
																											num3 = 1f;
																											array2 = array4;
																											obj3 = 0;
																											text = (string)(object)typeof(RectTransform);
																											ex2 = (NullReferenceException)(object)transform7;
																											if (flag44)
																											{
																												goto IL_13aa;
																											}
																											Transform parent2 = gameObject2.transform;
																											transform8.SetParent(parent2, worldPositionStays: false);
																											((RectTransform)transform8).anchorMin = vector;
																											nint num11 = (nint)typeof(Vector2);
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1575 @ rax_v102 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																											nint num12 = 0;
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1576 @ rdx_v78 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
																											num3 = 0f;
																											((RectTransform)transform8).anchorMax = vector;
																											((RectTransform)transform8).offsetMax = vector;
																											((RectTransform)transform8).offsetMin = vector;
																											Text component4 = gameObject3.GetComponent<Text>();
																											Font font;
																											if (DataManager.instance != null)
																											{
																												bool flag45 = (object)DataManager.instance == null;
																												vector2 = vector;
																												array2 = null;
																												obj3 = 0;
																												text = null;
																												if (flag45)
																												{
																													goto IL_0f7a;
																												}
																												font = DataManager.instance.GetCurrentFont();
																												text = null;
																											}
																											else
																											{
																												font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
																												text = (string)0;
																											}
																											bool flag46 = (object)component4 == null;
																											vector2 = vector;
																											array2 = null;
																											obj3 = 0;
																											if (!flag46)
																											{
																												component4.font = font;
																												component4.fontSize = 26;
																												vector2 = (Vector2)Ink;
																												component4.color = (Color)(&vector3);
																												component4.alignment = TextAnchor.MiddleCenter;
																												component4.horizontalOverflow = HorizontalWrapMode.Overflow;
																												component4.verticalOverflow = VerticalWrapMode.Overflow;
																												nint num13 = (nint)component4;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1735 @ r8_v44 (Il2CppClass<UnityEngine.UI.Text>)+2D0]");
																												array2 = (Type[])0;
																												component4.raycastTarget = false;
																												HintTooltip instance6 = _instance;
																												bool flag47 = (object)_instance == null;
																												obj3 = 0;
																												text = null;
																												if (!flag47)
																												{
																													instance6._text = component4;
																													gameObject.SetActive(value: false);
																													return;
																												}
																											}
																										}
																										else
																										{
																											Transform transform9 = gameObject4.transform;
																											text = null;
																										}
																									}
																									goto IL_0f7a;
																								}
																							}
																							goto IL_0f5e;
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
													goto IL_0f7a;
												}
											}
											goto IL_0f5e;
										}
									}
								}
							}
						}
						goto IL_0f7a;
					}
				}
				goto IL_0f5e;
			}
			goto IL_0f7a;
			IL_0f5e:
			throw new IndexOutOfRangeException();
			IL_0f7a:
			ex2 = new NullReferenceException();
			goto IL_13aa;
			IL_1362:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			typeFromHandle4 = transform4;
			goto IL_1357;
			IL_1392:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			typeFromHandle7 = ex;
			goto IL_137a;
			IL_137a:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			transform4 = transform5;
			goto IL_1362;
			IL_1357:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			return;
			IL_13aa:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			ex = ex2;
			goto IL_1392;
		}

		private unsafe static Sprite Rounded()
		{
			//IL_008b: Expected Obj, but got I4
			//IL_0094: Expected Obj, but got I4
			//IL_02d3: Expected Obj, but got I4
			//IL_0142: Unknown result type (might be due to invalid IL or missing references)
			//IL_0147: Expected Obj, but got Unknown
			//IL_0173: Unknown result type (might be due to invalid IL or missing references)
			//IL_0178: Expected Obj, but got Unknown
			//IL_0181: Unknown result type (might be due to invalid IL or missing references)
			//IL_0186: Expected Obj, but got Unknown
			//IL_01e0: Expected VT, but got Ref
			if (_rounded == null)
			{
				bool flag = default;
				Texture2D texture2D = new Texture2D(32, 32, TextureFormat.RGBA32, flag);
				if ((object)texture2D != null)
				{
					texture2D.wrapMode = TextureWrapMode.Clamp;
					Color32[] array = new Color32[1024];
					object obj = 0;
					object obj2 = 0;
					Vector2 vector = default;
					object obj5 = default;
					SpriteMeshType meshType = default;
					Vector4 border = default;
					while (true)
					{
						float num = (float)obj2 + 0.5f;
						object obj3 = 0;
						while (true)
						{
							float num2 = (float)obj3 + 0.5f;
							if (10f > num2 || num2 > 22f)
							{
							}
							if (!(10f > num))
							{
								bool flag2 = !(num > 22f);
								float num3 = num;
								if (!flag2)
								{
									num3 = 22f;
								}
							}
							else
							{
								float num3 = 10f;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804A2640");
							float num4 = 10f - (float)vector;
							float num5 = num4 + 0.5f;
							if (0f > num5 || num5 > 1f)
							{
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvttss2si eax,xmm1\"");
							if (array == null)
							{
								break;
							}
							object obj4 = obj + obj3;
							obj3++;
							_ = 65535;
							if ((nint)obj3 < 32)
							{
								continue;
							}
							goto IL_016a;
						}
						break;
						IL_016a:
						obj2++;
						obj += 32;
						if ((nint)obj >= 1024)
						{
							texture2D.SetPixels32(array);
							texture2D.Apply();
							Sprite rounded = Sprite.Create(texture2D, (Rect)(&obj5), vector, 100f, flag ? 1u : 0u, meshType, border);
							_rounded = rounded;
							return _rounded;
						}
					}
				}
				return (Sprite)(object)new NullReferenceException();
			}
			return _rounded;
		}

		static HintTooltip()
		{
			//IL_0013: Expected I, but got Obj
			//IL_002d: Expected VT, but got I4
			nint num = (nint)typeof(HintTooltip);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v24 @ rax_v2 (Il2CppClass<WRMY.Lobby.HintTooltip>)+B8]");
			nint num2 = 0;
			CursorOffset = (Vector2)1102053376;
			_ = 3251634176L;
			Color color = default;
			Bg = color;
			Ink = color;
		}
	}
}
