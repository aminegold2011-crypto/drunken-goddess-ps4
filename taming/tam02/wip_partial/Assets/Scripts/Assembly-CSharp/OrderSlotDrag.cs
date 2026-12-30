using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class OrderSlotDrag : MonoBehaviour, IBeginDragHandler, IEventSystemHandler, IDragHandler, IEndDragHandler
{
	public int index;

	private RectTransform ghost;

	private Text sourceLabel;

	private Color sourceColor;

	private int dropIndex = -1;

	public void Init(int slotIndex)
	{
		index = slotIndex;
	}

	public unsafe void OnBeginDrag(PointerEventData eventData)
	{
		//IL_00bb: Expected VT, but got F4
		//IL_00d5: Expected VT, but got Ref
		PointerEventData pointerEventData;
		if (ActionOrderManager.Instance != null && ActionOrderManager.Instance.CanReorder(index))
		{
			Text orderLabel = ActionOrderManager.Instance.GetOrderLabel(index);
			sourceLabel = orderLabel;
			bool flag = sourceLabel != null;
			pointerEventData = eventData;
			if (flag)
			{
				sourceColor = (Color)sourceLabel.color.r;
				BuildGhost();
				object obj = default;
				sourceLabel.color = (Color)(&obj);
				Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 212 Invalid \"Jump target not found in method: 0x180598CB0\"");
				PointerEventData pointerEventData2 = default;
				pointerEventData = pointerEventData2;
			}
		}
		else
		{
			pointerEventData = eventData;
		}
		pointerEventData.pointerDrag = null;
	}

	public unsafe void OnDrag(PointerEventData eventData)
	{
		//IL_0269: Expected Obj, but got Ref
		//IL_014d: Expected Obj, but got Ref
		//IL_015d: Expected Obj, but got VT
		//IL_028a: Expected I, but got Obj
		//IL_02b3: Expected Obj, but got I4
		//IL_02bb: Expected Obj, but got I
		UnityEngine.Object obj = ghost;
		if (!(ghost != null))
		{
			return;
		}
		bool flag = (object)ghost == null;
		UnityEngine.Object obj2 = null;
		Camera camera = null;
		if (!flag)
		{
			Transform parent = ghost.parent;
			bool flag2 = eventData == null;
			obj = parent;
			obj2 = null;
			camera = null;
			if (!flag2)
			{
				Camera pressEventCamera = eventData.pressEventCamera;
				bool flag3 = (object)parent == null;
				RectTransform rectTransform = null;
				if (!flag3)
				{
					bool flag4 = (object)parent.GetType() != typeof(RectTransform);
					rectTransform = null;
					if (!flag4)
					{
						rectTransform = (RectTransform)parent;
					}
					bool flag5 = (object)rectTransform == null;
					obj = parent;
					obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
					camera = null;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						return;
					}
				}
				Vector2 vector = default;
				bool flag6 = RectTransformUtility.ScreenPointToLocalPointInRectangle(rectTransform, vector, pressEventCamera, out var localPoint);
				bool flag7 = !flag6;
				camera = pressEventCamera;
				object obj3;
				if (!flag7)
				{
					bool flag8 = (object)ghost == null;
					obj3 = (object)(&localPoint);
					obj = parent;
					obj2 = (UnityEngine.Object)vector;
					camera = pressEventCamera;
					if (flag8)
					{
						goto IL_01e7;
					}
					ghost.anchoredPosition = localPoint;
					camera = null;
				}
				obj = ActionOrderManager.Instance;
				Camera pressEventCamera2 = eventData.pressEventCamera;
				bool flag9 = (object)ActionOrderManager.Instance == null;
				obj3 = (object)(&localPoint);
				obj2 = null;
				if (!flag9)
				{
					int num = ActionOrderManager.Instance.SlotIndexAt(vector, pressEventCamera2);
					if (num == dropIndex)
					{
						return;
					}
					dropIndex = num;
					nint num2 = (nint)typeof(ActionOrderManager);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v451 @ rcx_v20 (Il2CppClass<ActionOrderManager>)+B8]");
					nint num3 = 0;
					bool flag10 = (object)ActionOrderManager.Instance == null;
					obj3 = 0;
					obj2 = (UnityEngine.Object)num3;
					camera = pressEventCamera2;
					if (!flag10)
					{
						ActionOrderManager.Instance.ShowDropTarget(num);
						return;
					}
				}
			}
		}
		goto IL_01e7;
		IL_01e7:
		throw new NullReferenceException();
	}

	public unsafe void OnEndDrag(PointerEventData eventData)
	{
		//IL_0064: Expected I4, but got I8
		//IL_00dd: Expected I4, but got I8
		//IL_00a1: Expected VT, but got Ref
		if (ghost != null)
		{
			GameObject obj = ghost.gameObject;
			UnityEngine.Object.Destroy(obj);
			ghost = null;
			ActionOrderManager.Instance.ShowDropTarget(-1);
			if (sourceLabel != null)
			{
				object obj2 = default;
				sourceLabel.color = (Color)(&obj2);
			}
			Camera pressEventCamera = eventData.pressEventCamera;
			Vector2 screenPosition = default;
			int num = ActionOrderManager.Instance.SlotIndexAt(screenPosition, pressEventCamera);
			dropIndex = -1;
			if (num >= 0 && ActionOrderManager.Instance.CanReorder(index))
			{
				ActionOrderManager.Instance.MoveSelected(index, num);
			}
		}
	}

	private unsafe void OnDisable()
	{
		//IL_0094: Expected VT, but got Ref
		if (ghost != null)
		{
			GameObject obj = ghost.gameObject;
			UnityEngine.Object.Destroy(obj);
		}
		ghost = null;
		if (sourceLabel != null)
		{
			object obj2 = default;
			sourceLabel.color = (Color)(&obj2);
		}
	}

	private unsafe void BuildGhost()
	{
		//IL_0026: Expected I, but got Obj
		//IL_007d: Expected VT, but got Obj
		//IL_0095: Expected I, but got Obj
		//IL_0139: Expected VT, but got Obj
		//IL_00d6: Expected I, but got Obj
		//IL_01c7: Expected VT, but got Obj
		//IL_0167: Expected I, but got Obj
		//IL_0177: Expected Obj, but got I
		//IL_027e: Expected Obj, but got I4
		//IL_0287: Expected I, but got Obj
		//IL_01f5: Expected I, but got Obj
		//IL_0205: Expected Obj, but got I
		//IL_0c3f: Expected Obj, but got I4
		//IL_02d6: Expected I, but got Obj
		//IL_037f: Expected Obj, but got I4
		//IL_0342: Expected I, but got Obj
		//IL_0c7b: Expected Obj, but got I4
		//IL_03ca: Expected Obj, but got I4
		//IL_03d2: Expected I, but got Obj
		//IL_0358: Expected I, but got Obj
		//IL_041d: Expected Obj, but got I4
		//IL_0422: Expected I, but got Obj
		//IL_0449: Expected VT, but got F4
		//IL_0458: Expected VT, but got F4
		//IL_046c: Expected VT, but got F4
		//IL_04aa: Expected Obj, but got I4
		//IL_04af: Expected I, but got Obj
		//IL_0cc6: Expected Obj, but got I4
		//IL_0d10: Expected Obj, but got I4
		//IL_0d18: Expected I, but got Obj
		//IL_0d20: Expected Obj, but got Ref
		//IL_0549: Expected VT, but got F4
		//IL_0588: Expected Obj, but got I4
		//IL_063b: Expected Obj, but got I4
		//IL_064a: Expected Obj, but got I4
		//IL_0660: Expected I, but got Obj
		//IL_0670: Expected Obj, but got I
		//IL_067d: Expected VT, but got Ref
		//IL_069a: Expected VT, but got Obj
		//IL_06cc: Expected Obj, but got I4
		//IL_06d1: Expected I, but got Obj
		//IL_078c: Expected VT, but got Obj
		//IL_0712: Expected I, but got Obj
		//IL_0722: Expected Obj, but got I
		//IL_0755: Expected Obj, but got I4
		//IL_086e: Expected Obj, but got I4
		//IL_0877: Expected I, but got Obj
		//IL_07ba: Expected I, but got Obj
		//IL_07ca: Expected Obj, but got I
		//IL_07fd: Expected Obj, but got I4
		//IL_08cb: Expected Obj, but got I4
		//IL_08d9: Expected I, but got Obj
		//IL_0da7: Expected Obj, but got I4
		//IL_0db5: Expected I, but got Obj
		//IL_0dd0: Expected VT, but got F4
		//IL_0de2: Expected VT, but got F4
		//IL_0df5: Expected I, but got Obj
		//IL_0e15: Expected F4, but got I
		//IL_0e22: Expected VT, but got F4
		//IL_0e2f: Expected VT, but got F4
		//IL_096b: Expected Obj, but got I4
		//IL_09bd: Expected Obj, but got I4
		//IL_09c2: Expected I, but got Obj
		//IL_0a0e: Expected Obj, but got I4
		//IL_0a16: Expected I, but got Obj
		//IL_0a76: Expected Obj, but got I4
		//IL_0ae0: Expected I, but got Obj
		//IL_0aea: Expected F4, but got VT
		//IL_0afa: Expected Obj, but got I
		//IL_0b07: Expected VT, but got Ref
		//IL_0b2b: Expected Obj, but got I4
		//IL_0b49: Expected I, but got Obj
		//IL_0b5b: Expected I, but got Obj
		Canvas componentInParent = GetComponentInParent<Canvas>();
		bool flag = (object)componentInParent == null;
		nint num = 0;
		Component component = this;
		Transform transform4;
		Transform transform5;
		Transform typeFromHandle4;
		if (!flag)
		{
			Canvas rootCanvas = componentInParent.rootCanvas;
			bool flag2 = (object)rootCanvas == null;
			num = unchecked((nint)null);
			component = componentInParent;
			if (!flag2)
			{
				Transform canvasRoot = rootCanvas.transform;
				Transform transform = Letterbox16x9.ContentRoot(canvasRoot);
				Type[] array = new Type[3];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag3 = array == null;
				num = unchecked((nint)null);
				component = (Component)(object)typeof(RectTransform);
				if (!flag3)
				{
					if ((object)typeFromHandle != null)
					{
						nint num2 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v602 @ rdx_v93 (Il2CppClass<System.Type[]>)+40]");
						num = 0;
						Canvas componentInParent2 = ((Component)(object)typeFromHandle).GetComponentInParent<Canvas>();
						bool flag4 = (object)componentInParent2 == null;
						component = (Component)(object)typeFromHandle;
						if (flag4)
						{
							Canvas componentInParent3 = component.GetComponentInParent<Canvas>();
							throw componentInParent3;
						}
					}
					array[0] = typeFromHandle;
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
					if ((object)typeFromHandle2 != null)
					{
						nint num3 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v858 @ rdx_v91 (Il2CppClass<System.Type[]>)+40]");
						object obj = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj2 = default;
						bool flag5 = obj2 == null;
						Canvas canvas = (Canvas)(object)typeFromHandle2;
						if (flag5)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type = default;
							throw type;
						}
					}
					array[1] = typeFromHandle2;
					Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
					if ((object)typeFromHandle3 != null)
					{
						nint num4 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v935 @ rdx_v89 (Il2CppClass<System.Type[]>)+40]");
						object obj3 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj4 = default;
						bool flag6 = obj4 == null;
						Type type2 = typeFromHandle3;
						if (flag6)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type3 = default;
							throw type3;
						}
					}
					array[2] = typeFromHandle3;
					GameObject gameObject = new GameObject("OrderDragGhost", array);
					bool flag7 = (object)gameObject == null;
					Type[] array2 = array;
					object obj5 = 0;
					num = unchecked((nint)"OrderDragGhost");
					component = (Component)(object)gameObject;
					if (!flag7)
					{
						Transform transform2 = gameObject.transform;
						if ((object)transform2 == null)
						{
							ghost = null;
							num = unchecked((nint)null);
						}
						else
						{
							bool flag8 = (object)transform2.GetType() != typeof(RectTransform);
							Transform transform3 = null;
							if (!flag8)
							{
								transform3 = transform2;
							}
							bool flag9 = (object)transform3 == null;
							array2 = array;
							obj5 = 0;
							typeFromHandle4 = (Transform)(object)typeof(RectTransform);
							if (flag9)
							{
								goto IL_0e41;
							}
							ghost = (RectTransform)transform3;
							bool flag10 = (object)transform2.GetType() != typeof(RectTransform);
							num = unchecked((nint)null);
							if (!flag10)
							{
								num = (nint)transform2;
							}
							bool flag11 = num == 0;
							array2 = array;
							obj5 = 0;
							transform4 = (Transform)(object)typeof(RectTransform);
							if (flag11)
							{
								goto IL_0e51;
							}
						}
						bool flag12 = (object)ghost == null;
						array2 = array;
						obj5 = 0;
						component = ghost;
						if (!flag12)
						{
							ghost.SetParent(transform, worldPositionStays: false);
							bool flag13 = (object)ghost == null;
							array2 = null;
							obj5 = 0;
							num = (nint)transform;
							component = ghost;
							if (!flag13)
							{
								ghost.SetAsLastSibling();
								bool flag14 = (object)ghost == null;
								float num5 = 0.5f;
								array2 = null;
								obj5 = 0;
								num = unchecked((nint)null);
								component = ghost;
								if (!flag14)
								{
									float num6 = default;
									ghost.pivot = (Vector2)num6;
									ghost.anchorMax = (Vector2)num6;
									ghost.anchorMin = (Vector2)num6;
									transform5 = base.transform;
									bool flag15 = (object)transform5 == null;
									num5 = 0.5f;
									array2 = (Type[])(object)typeof(RectTransform);
									obj5 = 0;
									num = unchecked((nint)null);
									component = this;
									if (!flag15)
									{
										bool flag16 = (object)transform5.GetType() != typeof(RectTransform);
										Transform transform6 = null;
										if (!flag16)
										{
											transform6 = transform5;
										}
										bool flag17 = (object)transform6 == null;
										num5 = 0.5f;
										array2 = (Type[])(object)typeof(RectTransform);
										obj5 = 0;
										if (flag17)
										{
											goto IL_0e69;
										}
										bool flag18 = (object)transform5.GetType() != typeof(RectTransform);
										RectTransform rectTransform = null;
										if (!flag18)
										{
											rectTransform = (RectTransform)transform5;
										}
										Rect rect = rectTransform.rect;
										bool flag19 = (object)ghost == null;
										float num7 = num6;
										num5 = num6;
										array2 = null;
										obj5 = 0;
										num = (nint)rectTransform;
										float num8 = default;
										component = (Component)(&num8);
										if (!flag19)
										{
											ghost.sizeDelta = (Vector2)num6;
											CanvasGroup component2 = gameObject.GetComponent<CanvasGroup>();
											bool flag20 = (object)component2 == null;
											num7 = num6;
											num5 = num6;
											array2 = null;
											obj5 = 0;
											num = 0;
											component = (Component)(object)gameObject;
											if (!flag20)
											{
												component2.blocksRaycasts = false;
												component2.alpha = 0.9f;
												Image component3 = gameObject.GetComponent<Image>();
												RoundedSprite.Apply(component3, 12f);
												float num9 = 65464f / 255f;
												float num10 = 16759002f / 255f;
												bool flag21 = (object)component3 == null;
												num7 = 255f;
												num5 = 244f / 255f;
												array2 = null;
												obj5 = 0;
												num = 0;
												component = (Component)255;
												if (!flag21)
												{
													nint num11 = (nint)component3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1232 @ r8_v23 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
													array2 = (Type[])0;
													component3.color = (Color)(&num8);
													Type[] array3 = new Type[2];
													Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
													bool flag22 = array3 == null;
													num7 = 255f;
													num5 = num6;
													obj5 = 0;
													num = unchecked((nint)null);
													component = (Component)(object)typeof(RectTransform);
													if (!flag22)
													{
														if ((object)typeFromHandle5 != null)
														{
															nint num12 = (nint)array3;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1269 @ rdx_v82 (Il2CppClass<System.Type[]>)+40]");
															object obj6 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
															object obj7 = default;
															bool flag23 = obj7 == null;
															num7 = 255f;
															num5 = num6;
															obj5 = 0;
															Type type4 = typeFromHandle5;
															if (flag23)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																Type type5 = default;
																throw type5;
															}
														}
														array3[0] = typeFromHandle5;
														Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
														if ((object)typeFromHandle6 != null)
														{
															nint num13 = (nint)array3;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1297 @ rdx_v80 (Il2CppClass<System.Type[]>)+40]");
															object obj8 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
															object obj9 = default;
															bool flag24 = obj9 == null;
															num7 = 255f;
															num5 = num6;
															obj5 = 0;
															Type type6 = typeFromHandle6;
															if (flag24)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																object obj10 = default;
																throw obj10;
															}
														}
														array3[1] = typeFromHandle6;
														GameObject gameObject2 = new GameObject("Label", array3);
														bool flag25 = (object)gameObject2 == null;
														num7 = 255f;
														num5 = num6;
														array2 = array3;
														obj5 = 0;
														num = unchecked((nint)"Label");
														component = (Component)(object)gameObject2;
														if (!flag25)
														{
															Transform transform7 = gameObject2.transform;
															bool flag26 = (object)transform7 == null;
															num7 = 255f;
															num5 = num6;
															array2 = array3;
															obj5 = 0;
															num = (nint)typeof(RectTransform);
															component = (Component)(object)gameObject2;
															if (!flag26)
															{
																bool flag27 = (object)transform7.GetType() != typeof(RectTransform);
																Transform transform8 = null;
																if (!flag27)
																{
																	transform8 = transform7;
																}
																bool flag28 = (object)transform8 == null;
																num7 = 255f;
																num5 = num6;
																array2 = array3;
																obj5 = 0;
																nint num14 = (nint)typeof(RectTransform);
																if (flag28)
																{
																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																	goto IL_0e69;
																}
																transform8.SetParent(ghost, worldPositionStays: false);
																((RectTransform)transform8).anchorMin = (Vector2)num6;
																((RectTransform)transform8).anchorMax = (Vector2)num6;
																nint num15 = (nint)typeof(Vector2);
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1399 @ rax_v87 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																nint num16 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1400 @ rdx_v64 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																num5 = 0f;
																((RectTransform)transform8).offsetMax = (Vector2)num6;
																((RectTransform)transform8).offsetMin = (Vector2)num6;
																Text component4 = gameObject2.GetComponent<Text>();
																bool flag29 = (object)sourceLabel == null;
																num7 = num6;
																array2 = null;
																obj5 = 0;
																num = 0;
																component = sourceLabel;
																if (!flag29)
																{
																	Font font = sourceLabel.font;
																	bool flag30 = (object)component4 == null;
																	num7 = num6;
																	array2 = null;
																	obj5 = 0;
																	num = unchecked((nint)null);
																	component = sourceLabel;
																	if (!flag30)
																	{
																		component4.font = font;
																		bool flag31 = (object)sourceLabel == null;
																		num7 = num6;
																		array2 = null;
																		obj5 = 0;
																		num = (nint)font;
																		component = sourceLabel;
																		if (!flag31)
																		{
																			int num17 = (component4.fontSize = sourceLabel.fontSize);
																			bool flag32 = (object)sourceLabel == null;
																			num7 = num6;
																			array2 = null;
																			obj5 = 0;
																			num = num17;
																			component = sourceLabel;
																			if (!flag32)
																			{
																				FontStyle fontStyle = sourceLabel.fontStyle;
																				component4.fontStyle = fontStyle;
																				component4.alignment = TextAnchor.MiddleCenter;
																				component4.horizontalOverflow = HorizontalWrapMode.Overflow;
																				nint num18 = (nint)component4;
																				num7 = (float)sourceColor;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1423 @ r8_v36 (Il2CppClass<UnityEngine.UI.Text>)+2B0]");
																				array2 = (Type[])0;
																				component4.color = (Color)(&num8);
																				component = sourceLabel;
																				bool flag33 = (object)sourceLabel == null;
																				obj5 = 0;
																				num = (nint)(&num8);
																				if (!flag33)
																				{
																					nint num19 = (nint)component;
																					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1426 @ rdx_v77 (Il2CppClass<UnityEngine.Component>)+5D8] (should have been resolved before IL gen)");
																					nint num20 = (nint)component4;
																					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: [v1429 @ r8_v38 (Il2CppClass<UnityEngine.UI.Text>)+5E8] (should have been resolved before IL gen)");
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
		IL_0e69:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		transform4 = transform5;
		goto IL_0e51;
		IL_0e51:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		typeFromHandle4 = transform4;
		goto IL_0e41;
		IL_0e41:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		throw new IndexOutOfRangeException();
	}

	public OrderSlotDrag()
	{
		//IL_000f: Expected I4, but got I8
	}
}
