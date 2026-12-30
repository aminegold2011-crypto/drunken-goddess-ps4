using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Image))]
public class SubPoseTogglePill : MonoBehaviour
{
	private static readonly Color FillColor;

	private static readonly Color BorderColor;

	private static readonly Color TextColor;

	private static readonly Color ArrowRed;

	private const float BorderWidth = 1.5f;

	private static Sprite chevron;

	public static readonly List<SubPoseTogglePill> All;

	private string labelKey;

	private Text label;

	private Image border;

	private Image fill;

	private Transform owner;

	private float leftEdge;

	private float centerY;

	private Vector2 offset;

	public bool ToLower
	{
		get
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7463]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			return labelKey == "subpose_to_lower";
		}
	}

	public bool OwnerVisible
	{
		get
		{
			//IL_009f: Expected I4, but got Obj
			if (owner == null)
			{
				return true;
			}
			if ((object)owner != null)
			{
				GameObject gameObject = owner.gameObject;
				if ((object)gameObject != null)
				{
					return gameObject.activeInHierarchy;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	private unsafe static Sprite Chevron
	{
		get
		{
			//IL_00a3: Expected VT, but got I4
			//IL_00a3: Expected VT, but got I4
			//IL_00ba: Expected VT, but got I4
			//IL_00ba: Expected VT, but got I4
			//IL_01e5: Expected VT, but got Ref
			//IL_020b: Expected Obj, but got I4
			//IL_013f: Expected Obj, but got I4
			//IL_016c: Expected VT, but got Ref
			if (chevron == null)
			{
				bool mipChain = default;
				Texture2D texture2D = new Texture2D(48, 30, TextureFormat.RGBA32, mipChain);
				if ((object)texture2D != null)
				{
					texture2D.wrapMode = TextureWrapMode.Clamp;
					texture2D.filterMode = FilterMode.Bilinear;
					int num = 0;
					Vector2 vector = default;
					object obj = default;
					bool flag3;
					do
					{
						int num2 = 0;
						bool flag2;
						do
						{
							float num3 = SegmentDistance(vector, (Vector2)1086324736, (Vector2)1103101952);
							float num4 = SegmentDistance(vector, (Vector2)1103101952, (Vector2)1109917696);
							bool flag = num4 > num3;
							float num5 = num3;
							if (!flag)
							{
								num5 = num4;
							}
							float num6 = 2.6f - num5;
							float num7 = num6 + 0.5f;
							if (0f > num7 || num7 > 1f)
							{
							}
							texture2D.SetPixel(num2, num, (Color)(&obj));
							num2++;
							flag2 = num2 < 48;
							obj = 1065353216;
						}
						while (flag2);
						num++;
						flag3 = num < 30;
						obj = 1065353216;
					}
					while (flag3);
					texture2D.Apply();
					Sprite sprite = Sprite.Create(texture2D, (Rect)(&obj), vector, 100f);
					chevron = sprite;
					return chevron;
				}
				return (Sprite)(object)new NullReferenceException();
			}
			return chevron;
		}
	}

	public static void Attach(GameObject toggle, string labelKey, Transform hand)
	{
		if (!(toggle != null))
		{
			return;
		}
		SubPoseTogglePill component = toggle.GetComponent<SubPoseTogglePill>();
		if (component == null)
		{
			SubPoseTogglePill subPoseTogglePill = toggle.AddComponent<SubPoseTogglePill>();
			subPoseTogglePill.labelKey = labelKey;
			subPoseTogglePill.Build(hand);
			List<object> all = (List<object>)(object)All;
			int version = all._version + 1;
			all._version = version;
			object[] items = all._items;
			if (all._size >= items.Length)
			{
				all.AddWithResize((object)subPoseTogglePill);
				return;
			}
			int size = all._size + 1;
			all._size = size;
			int num = default;
			items[num] = subPoseTogglePill;
		}
	}

	private unsafe void Build(Transform hand)
	{
		//IL_0df6: Expected I, but got Obj
		//IL_0e21: Expected I, but got Obj
		//IL_0178: Expected Obj, but got VT
		//IL_009d: Expected I, but got Obj
		//IL_00a2: Expected I, but got Obj
		//IL_0255: Expected I, but got Obj
		//IL_025d: Expected I, but got Obj
		//IL_02a1: Expected I, but got Obj
		//IL_02a9: Expected I, but got Obj
		//IL_0e44: Expected VT, but got Ref
		//IL_0e79: Expected I, but got Obj
		//IL_02de: Expected I, but got Obj
		//IL_0306: Expected VT, but got Ref
		//IL_0377: Expected I, but got Obj
		//IL_0380: Expected I, but got Obj
		//IL_03d2: Expected I, but got Obj
		//IL_03da: Expected I, but got Obj
		//IL_0416: Expected I, but got Obj
		//IL_041e: Expected I, but got Obj
		//IL_044a: Expected I, but got Obj
		//IL_0474: Expected I, but got Obj
		//IL_049a: Expected I, but got Obj
		//IL_04c2: Expected VT, but got Ref
		//IL_0504: Expected I, but got Obj
		//IL_0543: Expected I, but got Obj
		//IL_057d: Expected I, but got Obj
		//IL_05cc: Expected I, but got Obj
		//IL_0e9e: Expected I, but got Obj
		//IL_0ebe: Expected F4, but got I
		//IL_0680: Expected I, but got Obj
		//IL_0685: Expected I, but got Obj
		//IL_07b8: Expected I, but got Obj
		//IL_07bd: Expected I, but got Obj
		//IL_0806: Expected I, but got Obj
		//IL_0878: Expected I, but got Obj
		//IL_0881: Expected I, but got Obj
		//IL_08d8: Expected I, but got Obj
		//IL_0922: Expected VT, but got Ref
		//IL_0f39: Expected I, but got Obj
		//IL_099f: Expected I, but got Obj
		//IL_09a4: Expected I, but got Obj
		//IL_0a15: Expected I, but got Obj
		//IL_09bf: Expected VT, but got Ref
		//IL_09e6: Expected I, but got Obj
		//IL_0aad: Expected I, but got Obj
		//IL_0ab6: Expected I, but got Obj
		//IL_0b08: Expected I, but got Obj
		//IL_0b10: Expected I, but got Obj
		//IL_0f6f: Expected I, but got Obj
		//IL_0b45: Expected I, but got Obj
		//IL_0b6d: Expected VT, but got Ref
		//IL_0bde: Expected I, but got Obj
		//IL_0c2d: Expected I, but got Obj
		//IL_0c7c: Expected I, but got Obj
		//IL_0cf4: Expected I, but got Obj
		//IL_0fb3: Expected I, but got Obj
		//IL_0d6e: Expected I, but got Obj
		//IL_0d73: Expected I, but got Obj
		Transform transform = base.transform;
		bool flag = (object)transform == null;
		nint num = (nint)typeof(RectTransform);
		NullReferenceException ex;
		if (!flag)
		{
			bool flag2 = (object)transform.GetType() != typeof(RectTransform);
			Transform transform2 = null;
			if (!flag2)
			{
				transform2 = transform;
			}
			bool flag3 = (object)transform2 == null;
			num = (nint)typeof(RectTransform);
			ex = (NullReferenceException)(object)transform;
			if (flag3)
			{
				goto IL_0fc1;
			}
			Transform parent = transform2.parent;
			owner = parent;
			Vector2 vector = default;
			nint num2;
			if (hand != null)
			{
				bool flag4 = (object)hand == null;
				num2 = unchecked((nint)null);
				num = unchecked((nint)null);
				if (flag4)
				{
					goto IL_0dc0;
				}
				Transform parent2 = hand.parent;
				if (parent2 != null)
				{
					Transform parent3 = hand.parent;
					transform2.SetParent(parent3, worldPositionStays: true);
					int siblingIndex = hand.GetSiblingIndex();
					int siblingIndex2 = siblingIndex + 1;
					transform2.SetSiblingIndex(siblingIndex2);
					transform2.localScale = (Vector3)(&vector);
					int num3 = 0;
				}
			}
			Vector2 anchoredPosition = ((RectTransform)transform2).anchoredPosition;
			Vector2 sizeDelta = ((RectTransform)transform2).sizeDelta;
			Vector2 pivot = ((RectTransform)transform2).pivot;
			object obj = pivot * sizeDelta;
			float num4 = (float)anchoredPosition - (float)obj;
			leftEdge = num4;
			Vector2 anchoredPosition2 = ((RectTransform)transform2).anchoredPosition;
			Vector2 sizeDelta2 = ((RectTransform)transform2).sizeDelta;
			Vector2 pivot2 = ((RectTransform)transform2).pivot;
			object obj2 = default;
			float num5 = 0.5f - (float)obj2;
			object obj3 = default;
			float num6 = num5 * (float)obj3;
			object obj4 = default;
			float num7 = num6 + (float)obj4;
			centerY = num7;
			Vector2 vector2 = default;
			((RectTransform)transform2).pivot = vector2;
			Image image = (border = GetComponent<Image>());
			Sprite filled = RoundedSprite.Filled;
			bool flag5 = (object)border == null;
			float num8 = 0.5f;
			Vector2 vector3 = vector2;
			num2 = unchecked((nint)null);
			num = (nint)image;
			if (!flag5)
			{
				border.sprite = filled;
				bool flag6 = (object)border == null;
				num8 = 0.5f;
				vector3 = vector2;
				num2 = unchecked((nint)null);
				num = (nint)filled;
				if (!flag6)
				{
					border.type = Image.Type.Sliced;
					Image image2 = border;
					bool flag7 = (object)border == null;
					num8 = 0.5f;
					vector3 = vector2;
					num2 = unchecked((nint)null);
					num = 1;
					if (!flag7)
					{
						nint num9 = (nint)image2;
						vector3 = (Vector2)BorderColor;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v933 @ r8_v8 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
						num2 = 0;
						border.color = (Color)(&vector);
						bool flag8 = (object)border == null;
						num8 = 0.5f;
						num = (nint)(&vector);
						if (!flag8)
						{
							border.preserveAspect = false;
							GameObject gameObject = NewChild("Fill");
							bool flag9 = (object)gameObject == null;
							num8 = 0.5f;
							num2 = unchecked((nint)null);
							num = unchecked((nint)"Fill");
							if (!flag9)
							{
								Image image3 = (fill = gameObject.AddComponent<Image>());
								Sprite filled2 = RoundedSprite.Filled;
								bool flag10 = (object)fill == null;
								num8 = 0.5f;
								num2 = unchecked((nint)null);
								num = (nint)image3;
								if (!flag10)
								{
									fill.sprite = filled2;
									bool flag11 = (object)fill == null;
									num8 = 0.5f;
									num2 = unchecked((nint)null);
									num = (nint)filled2;
									if (!flag11)
									{
										fill.type = Image.Type.Sliced;
										nint num10 = (nint)typeof(SubPoseTogglePill);
										Image image4 = fill;
										bool flag12 = (object)fill == null;
										num8 = 0.5f;
										num2 = unchecked((nint)null);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v218 @ rax_v35 (Il2CppClass<SubPoseTogglePill>)+B8]");
										num = 0;
										if (!flag12)
										{
											nint num11 = (nint)image4;
											vector3 = (Vector2)FillColor;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v944 @ r8_v14 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
											num2 = 0;
											fill.color = (Color)(&vector);
											Image image5 = fill;
											bool flag13 = (object)fill == null;
											num8 = 0.5f;
											num = (nint)(&vector);
											if (!flag13)
											{
												nint num12 = (nint)image5;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v946 @ r8_v16 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
												num2 = 0;
												fill.raycastTarget = false;
												bool flag14 = (object)fill == null;
												num8 = 0.5f;
												num = unchecked((nint)null);
												if (!flag14)
												{
													GameObject gameObject2 = fill.gameObject;
													bool flag15 = (object)gameObject2 == null;
													num8 = 0.5f;
													num = unchecked((nint)null);
													if (!flag15)
													{
														LayoutElement layoutElement = gameObject2.AddComponent<LayoutElement>();
														bool flag16 = (object)layoutElement == null;
														num8 = 0.5f;
														num = 0;
														if (!flag16)
														{
															nint num13 = (nint)layoutElement;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v948 @ r8_v18 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
															int num3 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v948 @ r8_v18 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
															num2 = 0;
															layoutElement.ignoreLayout = true;
															bool flag17 = (object)fill == null;
															num8 = 0.5f;
															num = 1;
															if (!flag17)
															{
																RectTransform rectTransform = fill.rectTransform;
																nint num14 = (nint)typeof(Vector2);
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v274 @ rcx_v40 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																nint num15 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v207 @ rdx_v34 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																num8 = 0f;
																bool flag18 = (object)rectTransform == null;
																num = num15;
																if (!flag18)
																{
																	rectTransform.anchorMin = vector2;
																	rectTransform.anchorMax = vector2;
																	rectTransform.offsetMin = vector2;
																	rectTransform.offsetMax = vector2;
																	GameObject gameObject3 = base.gameObject;
																	bool flag19 = (object)gameObject3 == null;
																	num8 = -1.5f;
																	vector3 = vector2;
																	num2 = unchecked((nint)null);
																	num = unchecked((nint)null);
																	if (!flag19)
																	{
																		HorizontalLayoutGroup horizontalLayoutGroup = gameObject3.AddComponent<HorizontalLayoutGroup>();
																		int bottom = default;
																		RectOffset padding = new RectOffset(22, 26, 12, bottom);
																		bool flag20 = (object)horizontalLayoutGroup == null;
																		num8 = -1.5f;
																		vector3 = vector2;
																		num3 = 12;
																		num2 = 26;
																		num = 22;
																		if (!flag20)
																		{
																			horizontalLayoutGroup.padding = padding;
																			horizontalLayoutGroup.spacing = 12f;
																			horizontalLayoutGroup.childAlignment = TextAnchor.MiddleCenter;
																			horizontalLayoutGroup.childControlHeight = true;
																			horizontalLayoutGroup.childControlWidth = true;
																			horizontalLayoutGroup.childForceExpandHeight = false;
																			horizontalLayoutGroup.childForceExpandWidth = false;
																			GameObject gameObject4 = base.gameObject;
																			bool flag21 = (object)gameObject4 == null;
																			num8 = 12f;
																			vector3 = vector2;
																			num3 = 12;
																			num2 = unchecked((nint)null);
																			num = unchecked((nint)null);
																			if (!flag21)
																			{
																				ContentSizeFitter contentSizeFitter = gameObject4.AddComponent<ContentSizeFitter>();
																				bool flag22 = (object)contentSizeFitter == null;
																				num8 = 12f;
																				vector3 = vector2;
																				num3 = 12;
																				num2 = unchecked((nint)null);
																				num = 0;
																				if (!flag22)
																				{
																					contentSizeFitter.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
																					contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
																					GameObject gameObject5 = NewChild("Icon");
																					bool flag23 = (object)gameObject5 == null;
																					num8 = 12f;
																					vector3 = vector2;
																					num3 = 12;
																					num2 = unchecked((nint)null);
																					num = unchecked((nint)"Icon");
																					if (!flag23)
																					{
																						Image image6 = gameObject5.AddComponent<Image>();
																						Sprite sprite = Chevron;
																						bool flag24 = (object)image6 == null;
																						num8 = 12f;
																						vector3 = vector2;
																						num3 = 12;
																						num2 = unchecked((nint)null);
																						num = 0;
																						if (!flag24)
																						{
																							image6.sprite = sprite;
																							image6.preserveAspect = true;
																							vector3 = (Vector2)ArrowRed;
																							image6.color = (Color)(&vector);
																							image6.raycastTarget = false;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7463]");
																							if ((nint)0 == 0)
																							{
																								_ = 1;
																							}
																							bool flag25 = labelKey != "subpose_to_lower";
																							num8 = 12f;
																							vector = vector3;
																							num2 = unchecked((nint)null);
																							if (flag25)
																							{
																								RectTransform rectTransform2 = image6.rectTransform;
																								bool flag26 = (object)rectTransform2 == null;
																								float num16 = -1f;
																								num8 = 1f;
																								num3 = 12;
																								num2 = unchecked((nint)null);
																								num = unchecked((nint)null);
																								if (flag26)
																								{
																									goto IL_0dc0;
																								}
																								rectTransform2.localScale = (Vector3)(&vector);
																								num16 = -1f;
																								num8 = 1f;
																								vector3 = vector2;
																								vector = vector2;
																								num2 = unchecked((nint)null);
																							}
																							GameObject gameObject6 = image6.gameObject;
																							bool flag27 = (object)gameObject6 == null;
																							num3 = 12;
																							num = unchecked((nint)null);
																							if (!flag27)
																							{
																								LayoutElement layoutElement2 = gameObject6.AddComponent<LayoutElement>();
																								bool flag28 = (object)layoutElement2 == null;
																								num3 = 12;
																								num = 0;
																								if (!flag28)
																								{
																									layoutElement2.preferredWidth = 16f;
																									layoutElement2.preferredHeight = 10f;
																									GameObject gameObject7 = NewChild("Label");
																									bool flag29 = (object)gameObject7 == null;
																									num8 = 10f;
																									num3 = 12;
																									num2 = unchecked((nint)null);
																									num = unchecked((nint)"Label");
																									if (!flag29)
																									{
																										Text text = (label = gameObject7.AddComponent<Text>());
																										bool flag30 = (object)label == null;
																										num8 = 10f;
																										num3 = 12;
																										num2 = unchecked((nint)null);
																										num = (nint)text;
																										if (!flag30)
																										{
																											label.fontSize = 24;
																											Text text2 = label;
																											bool flag31 = (object)label == null;
																											num8 = 10f;
																											num3 = 12;
																											num2 = unchecked((nint)null);
																											num = 24;
																											if (!flag31)
																											{
																												nint num17 = (nint)text2;
																												vector3 = (Vector2)TextColor;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1153 @ r8_v49 (Il2CppClass<UnityEngine.UI.Text>)+2B0]");
																												num2 = 0;
																												label.color = (Color)(&vector);
																												bool flag32 = (object)label == null;
																												num8 = 10f;
																												num3 = 12;
																												num = (nint)(&vector);
																												if (!flag32)
																												{
																													label.alignment = TextAnchor.MiddleCenter;
																													bool flag33 = (object)label == null;
																													num8 = 10f;
																													num3 = 12;
																													num2 = unchecked((nint)null);
																													num = 4;
																													if (!flag33)
																													{
																														label.horizontalOverflow = HorizontalWrapMode.Overflow;
																														bool flag34 = (object)label == null;
																														num8 = 10f;
																														num3 = 12;
																														num2 = unchecked((nint)null);
																														num = 1;
																														if (!flag34)
																														{
																															label.verticalOverflow = VerticalWrapMode.Overflow;
																															bool flag35 = (object)label == null;
																															num8 = 10f;
																															num3 = 12;
																															num2 = unchecked((nint)null);
																															num = 1;
																															if (!flag35)
																															{
																																label.raycastTarget = false;
																																if (!(label != null))
																																{
																																	goto IL_0d9b;
																																}
																																Font currentFont = LanguageManager.GetCurrentFont();
																																bool flag36 = currentFont == null;
																																Font font = currentFont;
																																num = unchecked((nint)null);
																																if (flag36)
																																{
																																	Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
																																	font = builtinResource;
																																	num = 0;
																																}
																																bool flag37 = (object)label == null;
																																num8 = 10f;
																																num3 = 12;
																																num2 = unchecked((nint)null);
																																if (!flag37)
																																{
																																	label.font = font;
																																	string text3 = LanguageManager.GetText(labelKey);
																																	bool flag38 = (object)label == null;
																																	num8 = 10f;
																																	num3 = 12;
																																	num2 = unchecked((nint)null);
																																	num = unchecked((nint)null);
																																	if (!flag38)
																																	{
																																		label.text = text3;
																																		Relayout();
																																		goto IL_0d9b;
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
		goto IL_0dc0;
		IL_0d9b:
		Action value = Refresh;
		LanguageManager.OnLanguageChanged += value;
		return;
		IL_0fc1:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		return;
		IL_0dc0:
		ex = new NullReferenceException();
		goto IL_0fc1;
	}

	private GameObject NewChild(string name)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_003a: Expected VT, but got Obj
		//IL_006d: Expected I, but got Obj
		//IL_007d: Expected Obj, but got I
		//IL_009e: Expected VT, but got Obj
		//IL_010e: Expected I, but got Obj
		//IL_0117: Expected Obj, but got I4
		//IL_0127: Expected VT, but got Obj
		//IL_0168: Expected I, but got Obj
		//IL_0171: Expected Obj, but got I4
		//IL_017b: Expected VT, but got Obj
		Type[] array = new Type[1];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v13 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj2 = default;
					throw obj2;
				}
			}
			if (array.Length <= 0)
			{
				return (GameObject)(object)new IndexOutOfRangeException();
			}
			array[0] = typeFromHandle;
			GameObject gameObject = new GameObject(name, array);
			bool flag3 = (object)gameObject == null;
			nint num2 = (nint)array;
			object obj3 = 0;
			text = name;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag3)
			{
				Transform transform = gameObject.transform;
				Transform parent = base.transform;
				bool flag4 = (object)transform == null;
				num2 = (nint)array;
				obj3 = 0;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)this;
				if (!flag4)
				{
					transform.SetParent(parent, worldPositionStays: false);
					return gameObject;
				}
			}
		}
		throw new NullReferenceException();
	}

	private void Refresh()
	{
		if (label != null)
		{
			Font currentFont = LanguageManager.GetCurrentFont();
			bool flag = currentFont == null;
			Font font = currentFont;
			if (flag)
			{
				Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
				font = builtinResource;
			}
			label.font = font;
			string text = LanguageManager.GetText(labelKey);
			label.text = text;
			Relayout();
		}
	}

	private void OnRectTransformDimensionsChange()
	{
		Relayout();
	}

	private void Relayout()
	{
		if (!(label != null))
		{
			return;
		}
		Transform transform = base.transform;
		if ((object)transform != null)
		{
			bool flag = (object)transform.GetType() != typeof(RectTransform);
			Transform transform2 = null;
			if (!flag)
			{
				transform2 = transform;
			}
			bool flag2 = (object)transform2 == null;
			NullReferenceException ex = (NullReferenceException)(object)transform;
			if (!flag2)
			{
				Rect rect = ((RectTransform)transform2).rect;
				object obj = default;
				float radius = (float)obj * 0.5f;
				FitRadius(border, radius);
				float num = ((RectTransform)transform2).rect.height * 0.5f;
				float radius2 = num - 1.5f;
				FitRadius(fill, radius2);
				Rect rect2 = ((RectTransform)transform2).rect;
				Vector2 anchoredPosition = default;
				((RectTransform)transform2).anchoredPosition = anchoredPosition;
				return;
			}
		}
		else
		{
			NullReferenceException ex = new NullReferenceException();
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
	}

	private static void FitRadius(Image image, float radius)
	{
		if (image != null && image.sprite != null && 0f < radius)
		{
			Canvas canvas = image.canvas;
			float num;
			if (canvas != null)
			{
				float referencePixelsPerUnit = canvas.referencePixelsPerUnit;
				num = referencePixelsPerUnit;
			}
			else
			{
				num = 100f;
			}
			Vector4 vector = image.sprite.border;
			float pixelsPerUnit = image.sprite.pixelsPerUnit;
			float num2 = vector.x * num;
			float num3 = pixelsPerUnit * radius;
			float pixelsPerUnitMultiplier = num2 / num3;
			image.pixelsPerUnitMultiplier = pixelsPerUnitMultiplier;
		}
	}

	public void SetOffset(Vector2 value)
	{
		//IL_000f: Expected Obj, but got VT
		//IL_001f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0024: Expected Obj, but got Unknown
		//IL_0054: Invalid comparison between F4 and Obj
		object obj = value - offset;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (SubPoseTogglePill)+54]");
		object obj3 = default;
		object obj2 = obj3 - 0;
		object obj4 = obj * obj;
		object obj5 = obj2 * obj2;
		object obj6 = obj5 + obj4;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6))
		{
			offset = value;
			Relayout();
		}
	}

	private void OnDestroy()
	{
		Action value = Refresh;
		LanguageManager.OnLanguageChanged -= value;
		bool flag = ((List<object>)(object)All).Remove((object)this);
	}

	private static float SegmentDistance(Vector2 p, Vector2 a, Vector2 b)
	{
		//IL_000d: Expected Obj, but got VT
		//IL_0027: Expected Obj, but got VT
		//IL_00e6: Expected F4, but got I4
		//IL_01d7: Expected I, but got Obj
		//IL_015a: Expected F4, but got I4
		object obj = b - a;
		object obj3 = default;
		object obj4 = default;
		object obj2 = obj3 - obj4;
		object obj5 = p - a;
		object obj7 = default;
		object obj6 = obj7 - obj4;
		object obj8 = obj5 * obj;
		object obj9 = obj6 * obj2;
		object obj10 = obj2 * obj2;
		object obj11 = obj9 + obj8;
		object obj12 = obj * obj;
		object obj13 = obj10 + obj12;
		float num = (float)obj11 / (float)obj13;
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
		float num2 = (float)obj * num;
		float num3 = (float)obj2 * num;
		float num4 = num2 + (float)a;
		float num5 = num3 + (float)obj4;
		nint num6 = (nint)typeof(Math);
		float num7 = (float)p - num4;
		float num8 = (float)obj7 - num5;
		float num9 = num8 * num8;
		float num10 = num7 * num7;
		float num11 = num9 + num10;
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,xmm1\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v102 @ rcx_v2 (Il2CppClass<System.Math>)+E4]");
		if ((nint)0 <= (nint)0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtpd xmm0,xmm1\"");
			return 0f;
		}
		double num12 = Math.Sqrt(num11);
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsd2ss xmm0,xmm0\"");
		return (float)num12;
	}

	static SubPoseTogglePill()
	{
		Color color = default;
		FillColor = color;
		BorderColor = color;
		TextColor = color;
		ArrowRed = color;
		List<SubPoseTogglePill> all = new List<SubPoseTogglePill>();
		All = all;
	}
}
