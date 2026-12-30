using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class ModeRuleHint : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Panel")]
	[SerializeField]
	private float panelWidth = 600f;

	[Tooltip("Panel pivot. (0,1) = panel's top-left sits at the offset point")]
	[SerializeField]
	private Vector2 panelPivot;

	[Tooltip("Panel position from the icon center")]
	[SerializeField]
	private Vector2 panelOffset;

	[SerializeField]
	private int titleFontSize;

	[SerializeField]
	private int fontSize;

	[SerializeField]
	private Color panelColor;

	[SerializeField]
	private Color borderColor;

	[SerializeField]
	private Color textColor;

	[SerializeField]
	private Color bulletColor;

	[Header("Icon")]
	[Range(0f, 1f)]
	[SerializeField]
	private float normalAlpha;

	[Range(0f, 1f)]
	[SerializeField]
	private float hoverAlpha;

	[Tooltip("Normal massage only: seconds to fade the icon out/in while the rejection chance is shown (they overlap)")]
	[SerializeField]
	private float hideFadeSeconds;

	private GameObject panel;

	private RectTransform content;

	private Graphic icon;

	private CanvasGroup group;

	private void Start()
	{
		Graphic component = GetComponent<Graphic>();
		icon = component;
		SetIconAlpha(normalAlpha);
		CanvasGroup component2 = GetComponent<CanvasGroup>();
		group = component2;
		if (group == null)
		{
			GameObject gameObject = base.gameObject;
			CanvasGroup canvasGroup = gameObject.AddComponent<CanvasGroup>();
			group = canvasGroup;
		}
	}

	private void Update()
	{
		//IL_00e8: Expected F4, but got I4
		//IL_0278: Unknown result type (might be due to invalid IL or missing references)
		//IL_027d: Expected Obj, but got Unknown
		//IL_0285: Invalid comparison between F4 and Obj
		if (!(group != null))
		{
			return;
		}
		string text = RuleKey();
		bool flag;
		if (text == "hint_rule_normal" && ActionOrderManager.Instance != null)
		{
			bool isRejectChanceShown = ActionOrderManager.Instance.IsRejectChanceShown;
			flag = isRejectChanceShown;
		}
		else
		{
			flag = false;
		}
		float alpha = group.alpha;
		float num = ((!flag) ? 1f : 0f);
		float unscaledDeltaTime = Time.unscaledDeltaTime;
		bool flag2 = !(0.01f < hideFadeSeconds);
		float num2 = 0.01f;
		if (!flag2)
		{
			num2 = hideFadeSeconds;
		}
		float num3 = num - alpha;
		float num4 = unscaledDeltaTime / num2;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj = num3 & 0;
		float alpha2;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num4) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
		{
			float num5 = num - alpha;
			bool flag3 = !(num5 < 0f);
			float num6 = 1f;
			if (!flag3)
			{
				num6 = -1f;
			}
			float num7 = num6 * num4;
			alpha2 = num7 + alpha;
		}
		else
		{
			alpha2 = num;
		}
		group.alpha = alpha2;
		bool blocksRaycasts = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
		group.blocksRaycasts = blocksRaycasts;
		if (flag && panel != null && panel.activeSelf)
		{
			panel.SetActive(value: false);
			SetIconAlpha(normalAlpha);
		}
	}

	private void OnDisable()
	{
		if (panel != null)
		{
			panel.SetActive(value: false);
		}
		SetIconAlpha(normalAlpha);
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		//IL_0073: Expected Obj, but got I4
		//IL_0132: Expected F4, but got VT
		//IL_026e: Expected VT, but got F4
		//IL_0285: Expected Obj, but got I4
		//IL_0241: Expected Obj, but got I4
		//IL_0154: Expected VT, but got I
		//IL_01ae: Expected Obj, but got I4
		string text = RuleKey();
		if (text == null)
		{
			return;
		}
		if (panel == null)
		{
			Build();
		}
		bool flag = text == "hint_rule_normal";
		bool flag2 = (object)panel == null;
		string text2 = "hint_rule_normal";
		object obj = 0;
		NullReferenceException ex;
		if (!flag2)
		{
			Transform transform = panel.transform;
			bool flag3 = (object)transform == null;
			RectTransform rectTransform = null;
			if (!flag3)
			{
				bool flag4 = (object)transform.GetType() != typeof(RectTransform);
				Transform transform2 = null;
				if (!flag4)
				{
					transform2 = transform;
				}
				bool flag5 = (object)transform2 == null;
				rectTransform = (RectTransform)transform2;
				text2 = (string)(object)typeof(RectTransform);
				obj = 0;
				ex = (NullReferenceException)(object)transform;
				if (flag5)
				{
					goto IL_02a5;
				}
			}
			Vector2 vector = panelPivot;
			float num = ((!flag) ? ((float)panelPivot) : (1f - (float)panelPivot));
			bool flag6 = (object)rectTransform == null;
			Vector2 vector2 = (Vector2)num;
			text2 = (string)(object)typeof(RectTransform);
			obj = 0;
			if (!flag6)
			{
				Vector2 vector3 = default;
				rectTransform.pivot = vector3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ModeRuleHint)+30]");
				vector = (Vector2)0;
				if (!flag)
				{
					rectTransform.anchoredPosition = vector3;
				}
				string text3 = LanguageManager.GetText(text);
				Fill(text3);
				bool flag7 = (object)panel == null;
				vector2 = vector3;
				text2 = text3;
				obj = 0;
				if (!flag7)
				{
					panel.SetActive(value: true);
					SetIconAlpha(hoverAlpha);
					return;
				}
			}
		}
		ex = new NullReferenceException();
		goto IL_02a5;
		IL_02a5:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (panel != null)
		{
			panel.SetActive(value: false);
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 72 Invalid \"Jump target not found in method: 0x18058D9B0\"");
		throw new NullReferenceException();
	}

	private static string RuleKey()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A72E5]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (!SRouteMassage.IsOn)
		{
			bool isOn = MRouteMassage.IsOn;
			string result = "hint_rule_mroute";
			if (!isOn)
			{
				result = "hint_rule_normal";
			}
			return result;
		}
		return "hint_rule_sroute";
	}

	private unsafe void SetIconAlpha(float alpha)
	{
		//IL_0046: Expected VT, but got Ref
		if (icon != null)
		{
			Color color = icon.color;
			object obj = default;
			icon.color = (Color)(&obj);
		}
	}

	private unsafe void Build()
	{
		//IL_0014: Expected VT, but got Obj
		//IL_0030: Expected VT, but got I4
		//IL_0064: Expected VT, but got I4
		//IL_0088: Expected I, but got Obj
		//IL_0098: Expected VT, but got I
		//IL_00c9: Expected VT, but got I
		//IL_0122: Expected VT, but got Obj
		//IL_0143: Expected VT, but got I4
		//IL_0167: Expected I, but got Obj
		//IL_0177: Expected VT, but got I
		//IL_01a8: Expected VT, but got I
		//IL_0243: Expected VT, but got Obj
		//IL_0d4a: Expected VT, but got I4
		//IL_0d82: Expected I, but got Obj
		//IL_0362: Expected F4, but got I4
		//IL_03eb: Expected VT, but got I
		//IL_0418: Expected VT, but got Ref
		//IL_0420: Expected I, but got Obj
		//IL_0430: Expected Obj, but got I
		//IL_046a: Expected VT, but got I4
		//IL_04b8: Expected VT, but got I
		//IL_050e: Expected VT, but got Obj
		//IL_0546: Expected VT, but got I4
		//IL_057a: Expected VT, but got I4
		//IL_059e: Expected I, but got Obj
		//IL_05ae: Expected VT, but got I
		//IL_05f6: Expected VT, but got I
		//IL_0666: Expected VT, but got Obj
		//IL_0687: Expected VT, but got I4
		//IL_06ab: Expected I, but got Obj
		//IL_06bb: Expected VT, but got I
		//IL_0703: Expected VT, but got I
		//IL_0773: Expected VT, but got Obj
		//IL_0794: Expected VT, but got I4
		//IL_07b8: Expected I, but got Obj
		//IL_07c8: Expected VT, but got I
		//IL_0810: Expected VT, but got I
		//IL_08bb: Expected VT, but got Obj
		//IL_0915: Expected VT, but got Obj
		//IL_0e35: Expected I, but got Obj
		//IL_09bf: Expected VT, but got I
		//IL_0a3c: Expected VT, but got I
		//IL_0a69: Expected VT, but got Ref
		//IL_0a71: Expected I, but got Obj
		//IL_0a81: Expected Obj, but got I
		//IL_0abb: Expected VT, but got I4
		//IL_0b25: Expected Obj, but got I4
		//IL_0b37: Expected VT, but got I4
		//IL_0be0: Expected VT, but got I4
		//IL_0c33: Expected VT, but got I
		//IL_0c98: Expected VT, but got Obj
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Vector2 vector = (Vector2)0;
		Component typeFromHandle2 = (Component)(object)typeof(RectTransform);
		if (!flag)
		{
			bool flag2 = (object)typeFromHandle == null;
			Vector2 vector2 = (Vector2)0;
			Type typeFromHandle3 = typeof(RectTransform);
			if (!flag2)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v406 @ rdx_v84 (Il2CppClass<System.Type[]>)+40]");
				vector2 = (Vector2)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag3 = obj == null;
				typeFromHandle3 = typeFromHandle;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v406 @ rdx_v84 (Il2CppClass<System.Type[]>)+40]");
				Vector2 vector3 = (Vector2)0;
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
				Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				bool flag4 = (object)typeFromHandle4 == null;
				vector2 = (Vector2)0;
				typeFromHandle3 = typeof(Image);
				if (!flag4)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v634 @ rdx_v82 (Il2CppClass<System.Type[]>)+40]");
					vector2 = (Vector2)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj2 = default;
					bool flag5 = obj2 == null;
					typeFromHandle3 = typeFromHandle4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v634 @ rdx_v82 (Il2CppClass<System.Type[]>)+40]");
					Vector2 vector4 = (Vector2)0;
					Type type3 = typeFromHandle4;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj3 = default;
						throw obj3;
					}
				}
				if (array.Length > 1)
				{
					array[1] = typeFromHandle4;
					GameObject gameObject = (panel = new GameObject("RuleHintPanel", array));
					bool flag6 = (object)panel == null;
					Type[] array2 = array;
					int num3 = 0;
					vector = (Vector2)gameObject;
					typeFromHandle2 = (Component)(object)panel;
					if (!flag6)
					{
						Transform transform = panel.transform;
						bool flag7 = (object)transform == null;
						array2 = array;
						num3 = 0;
						if (!flag7)
						{
							bool flag8 = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag8)
							{
								transform2 = transform;
							}
							bool flag9 = (object)transform2 == null;
							array2 = array;
							num3 = 0;
							nint num4 = (nint)typeof(RectTransform);
							if (flag9)
							{
								goto IL_0e81;
							}
							Transform parent = base.transform;
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector5 = default;
							((RectTransform)transform2).anchorMax = vector5;
							((RectTransform)transform2).anchorMin = vector5;
							((RectTransform)transform2).pivot = vector5;
							((RectTransform)transform2).anchoredPosition = vector5;
							((RectTransform)transform2).sizeDelta = vector5;
							bool flag10 = (object)panel == null;
							Vector2 vector6 = vector5;
							float num5 = 0f;
							array2 = null;
							num3 = 0;
							vector = vector5;
							typeFromHandle2 = (Component)(object)panel;
							if (!flag10)
							{
								Image component = panel.GetComponent<Image>();
								RoundedSprite.Apply(component, 14f);
								bool flag11 = (object)component == null;
								vector6 = vector5;
								num5 = 14f;
								array2 = null;
								num3 = 0;
								vector = (Vector2)0;
								typeFromHandle2 = component;
								if (!flag11)
								{
									vector6 = (Vector2)borderColor;
									Vector2 vector7 = default;
									component.color = (Color)(&vector7);
									nint num6 = (nint)component;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1005 @ r8_v21 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
									array2 = (Type[])0;
									component.raycastTarget = false;
									bool flag12 = (object)panel == null;
									num5 = 14f;
									num3 = 0;
									vector = (Vector2)0;
									typeFromHandle2 = (Component)(object)panel;
									if (!flag12)
									{
										Canvas canvas = panel.AddComponent<Canvas>();
										bool flag13 = (object)canvas == null;
										num5 = 14f;
										num3 = 0;
										vector = (Vector2)0;
										typeFromHandle2 = (Component)(object)panel;
										if (!flag13)
										{
											canvas.overrideSorting = true;
											canvas.sortingOrder = 90;
											Type[] array3 = new Type[3];
											Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
											bool flag14 = array3 == null;
											num5 = 14f;
											array2 = null;
											num3 = 0;
											vector = (Vector2)0;
											typeFromHandle2 = (Component)(object)typeof(RectTransform);
											if (!flag14)
											{
												bool flag15 = (object)typeFromHandle5 == null;
												vector2 = (Vector2)0;
												typeFromHandle3 = typeof(RectTransform);
												if (!flag15)
												{
													nint num7 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1026 @ rdx_v80 (Il2CppClass<System.Type[]>)+40]");
													vector2 = (Vector2)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj4 = default;
													bool flag16 = obj4 == null;
													typeFromHandle3 = typeFromHandle5;
													num5 = 14f;
													array2 = null;
													num3 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1026 @ rdx_v80 (Il2CppClass<System.Type[]>)+40]");
													vector = (Vector2)0;
													typeFromHandle2 = (Component)(object)typeFromHandle5;
													if (flag16)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type4 = default;
														throw type4;
													}
												}
												bool flag17 = array3.Length <= 0;
												num5 = 14f;
												array2 = null;
												num3 = 0;
												if (!flag17)
												{
													array3[0] = typeFromHandle5;
													Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
													bool flag18 = (object)typeFromHandle6 == null;
													vector2 = (Vector2)0;
													typeFromHandle3 = typeof(Image);
													if (!flag18)
													{
														nint num8 = (nint)array3;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1054 @ rdx_v78 (Il2CppClass<System.Type[]>)+40]");
														vector2 = (Vector2)0;
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
														object obj5 = default;
														bool flag19 = obj5 == null;
														typeFromHandle3 = typeFromHandle6;
														num5 = 14f;
														array2 = null;
														num3 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1054 @ rdx_v78 (Il2CppClass<System.Type[]>)+40]");
														Vector2 vector8 = (Vector2)0;
														Type type5 = typeFromHandle6;
														if (flag19)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
															Type type6 = default;
															throw type6;
														}
													}
													bool flag20 = array3.Length <= 1;
													num5 = 14f;
													array2 = null;
													num3 = 0;
													if (!flag20)
													{
														array3[1] = typeFromHandle6;
														Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
														bool flag21 = (object)typeFromHandle7 == null;
														vector2 = (Vector2)0;
														typeFromHandle3 = typeof(LayoutElement);
														if (!flag21)
														{
															nint num9 = (nint)array3;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1082 @ rdx_v76 (Il2CppClass<System.Type[]>)+40]");
															vector2 = (Vector2)0;
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
															object obj6 = default;
															bool flag22 = obj6 == null;
															typeFromHandle3 = typeFromHandle7;
															num5 = 14f;
															array2 = null;
															num3 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1082 @ rdx_v76 (Il2CppClass<System.Type[]>)+40]");
															Vector2 vector9 = (Vector2)0;
															Type type7 = typeFromHandle7;
															if (flag22)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																object obj7 = default;
																throw obj7;
															}
														}
														bool flag23 = array3.Length <= 2;
														num5 = 14f;
														array2 = null;
														num3 = 0;
														if (!flag23)
														{
															array3[2] = typeFromHandle7;
															GameObject gameObject2 = new GameObject("Inner", array3);
															bool flag24 = (object)gameObject2 == null;
															num5 = 14f;
															array2 = array3;
															num3 = 0;
															vector = (Vector2)"Inner";
															typeFromHandle2 = (Component)(object)gameObject2;
															if (!flag24)
															{
																Transform transform3 = gameObject2.transform;
																bool flag25 = (object)transform3 == null;
																num5 = 14f;
																array2 = array3;
																num3 = 0;
																vector = (Vector2)typeof(RectTransform);
																typeFromHandle2 = (Component)(object)gameObject2;
																if (!flag25)
																{
																	bool flag26 = (object)transform3.GetType() != typeof(RectTransform);
																	Transform transform4 = null;
																	if (!flag26)
																	{
																		transform4 = transform3;
																	}
																	bool flag27 = (object)transform4 == null;
																	num5 = 14f;
																	array2 = array3;
																	num3 = 0;
																	num4 = (nint)typeof(RectTransform);
																	if (flag27)
																	{
																		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																		goto IL_0e81;
																	}
																	transform4.SetParent(transform2, worldPositionStays: false);
																	((RectTransform)transform4).anchorMin = vector5;
																	((RectTransform)transform4).anchorMax = vector5;
																	((RectTransform)transform4).offsetMin = vector5;
																	((RectTransform)transform4).offsetMax = vector5;
																	LayoutElement component2 = gameObject2.GetComponent<LayoutElement>();
																	bool flag28 = (object)component2 == null;
																	vector6 = vector5;
																	num5 = -3f;
																	array2 = null;
																	num3 = 0;
																	vector = (Vector2)0;
																	typeFromHandle2 = (Component)(object)gameObject2;
																	if (!flag28)
																	{
																		component2.ignoreLayout = true;
																		Image component3 = gameObject2.GetComponent<Image>();
																		RoundedSprite.Apply(component3, 11f);
																		bool flag29 = (object)component3 == null;
																		vector6 = vector5;
																		num5 = 11f;
																		array2 = null;
																		num3 = 0;
																		vector = (Vector2)0;
																		typeFromHandle2 = component3;
																		if (!flag29)
																		{
																			vector6 = (Vector2)panelColor;
																			component3.color = (Color)(&vector7);
																			nint num10 = (nint)component3;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1197 @ r8_v36 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
																			array2 = (Type[])0;
																			component3.raycastTarget = false;
																			bool flag30 = (object)panel == null;
																			num5 = 11f;
																			num3 = 0;
																			vector = (Vector2)0;
																			typeFromHandle2 = (Component)(object)panel;
																			if (!flag30)
																			{
																				VerticalLayoutGroup verticalLayoutGroup = panel.AddComponent<VerticalLayoutGroup>();
																				int bottom = default;
																				RectOffset rectOffset = new RectOffset(26, 26, 18, bottom);
																				bool flag31 = (object)verticalLayoutGroup == null;
																				num5 = 11f;
																				array2 = (Type[])26;
																				num3 = 18;
																				vector = (Vector2)26;
																				typeFromHandle2 = (Component)(object)rectOffset;
																				if (!flag31)
																				{
																					verticalLayoutGroup.padding = rectOffset;
																					verticalLayoutGroup.spacing = 8f;
																					verticalLayoutGroup.childControlHeight = true;
																					verticalLayoutGroup.childControlWidth = true;
																					verticalLayoutGroup.childForceExpandWidth = true;
																					verticalLayoutGroup.childForceExpandHeight = false;
																					bool flag32 = (object)panel == null;
																					num5 = 8f;
																					array2 = null;
																					num3 = 18;
																					vector = (Vector2)0;
																					typeFromHandle2 = (Component)(object)panel;
																					if (!flag32)
																					{
																						ContentSizeFitter contentSizeFitter = panel.AddComponent<ContentSizeFitter>();
																						bool flag33 = (object)contentSizeFitter == null;
																						num5 = 8f;
																						array2 = null;
																						num3 = 18;
																						vector = (Vector2)0;
																						typeFromHandle2 = (Component)(object)panel;
																						if (!flag33)
																						{
																							contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
																							content = (RectTransform)transform2;
																							bool flag34 = (object)panel == null;
																							num5 = 8f;
																							array2 = null;
																							num3 = 18;
																							vector = (Vector2)transform2;
																							typeFromHandle2 = (Component)(object)panel;
																							if (!flag34)
																							{
																								panel.SetActive(value: false);
																								return;
																							}
																						}
																					}
																				}
																			}
																		}
																	}
																}
															}
															goto IL_0cdd;
														}
													}
												}
												goto IL_0cc1;
											}
										}
									}
								}
							}
						}
						else
						{
							Transform transform5 = base.transform;
							vector = (Vector2)0;
							typeFromHandle2 = this;
						}
					}
					goto IL_0cdd;
				}
			}
			goto IL_0cc1;
		}
		goto IL_0cdd;
		IL_0e81:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		return;
		IL_0cc1:
		throw new IndexOutOfRangeException();
		IL_0cdd:
		throw new NullReferenceException();
	}

	private unsafe void Fill(string text)
	{
		//IL_0178: Expected Obj, but got I4
		//IL_0181: Expected Obj, but got I4
		//IL_010c: Expected Obj, but got I4
		//IL_00c9: Expected I, but got Obj
		//IL_0820: Unknown result type (might be due to invalid IL or missing references)
		//IL_0825: Expected Obj, but got Unknown
		//IL_024c: Expected VT, but got Obj
		//IL_0551: Expected VT, but got Obj
		//IL_02c2: Expected VT, but got Obj
		//IL_05e8: Expected VT, but got Obj
		//IL_027a: Expected I, but got Obj
		//IL_057f: Expected I, but got Obj
		//IL_058f: Expected Obj, but got I
		//IL_067f: Expected VT, but got Obj
		//IL_02f0: Expected I, but got Obj
		//IL_0300: Expected Obj, but got I
		//IL_0616: Expected I, but got Obj
		//IL_0626: Expected Obj, but got I
		//IL_06ad: Expected I, but got Obj
		//IL_06bd: Expected Obj, but got I
		//IL_041a: Expected VT, but got Ref
		//IL_0789: Expected VT, but got Ref
		//IL_07a4: Expected VT, but got F4
		//IL_07ac: Expected VT, but got F4
		//IL_04b5: Unknown result type (might be due to invalid IL or missing references)
		//IL_04ba: Expected Obj, but got Unknown
		bool flag = (nint)content < 0;
		int childCount = content.childCount;
		int num = childCount - 1;
		if (!flag)
		{
			object obj2;
			do
			{
				Transform child = content.GetChild(num);
				string text2 = child.name;
				bool flag2 = text2 == "Inner";
				bool flag3 = (flag2 ? 1 : 0) < (false ? 1 : 0);
				if (!flag2)
				{
					GameObject gameObject = child.gameObject;
					gameObject.SetActive(value: false);
					GameObject obj = child.gameObject;
					nint num2 = (nint)typeof(UnityEngine.Object);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v867 @ rcx_v12 (Il2CppClass<UnityEngine.Object>)+E4]");
					flag3 = (nint)0 < (nint)0;
					UnityEngine.Object.Destroy(obj);
				}
				num--;
				obj2 = !flag3;
			}
			while (obj2 != null);
		}
		Font currentFont = LanguageManager.GetCurrentFont();
		string text3 = text.Replace("\\n", "\n");
		string[] array = text3.Split('\n');
		int num3 = 0;
		object obj3 = 0;
		object obj4 = 0;
		object obj5 = default;
		Type type = default;
		object obj7 = default;
		Type type3 = default;
		Color color = default;
		Color color3 = default;
		Font font = default;
		object obj9 = default;
		Type type5 = default;
		object obj11 = default;
		Type type7 = default;
		object obj13 = default;
		float num10 = default;
		while (true)
		{
			if ((nint)obj3 >= array.Length)
			{
				return;
			}
			string text4 = array[obj4].Trim();
			string text5 = text4.TrimStart('・', '·', '•', '-');
			string text6 = text5.Trim();
			if (text6.Length != 0)
			{
				Color color2;
				float num6;
				if (obj4 != null)
				{
					Type[] array2 = new Type[2];
					Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					if ((object)typeFromHandle != null)
					{
						nint num4 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						if (obj5 == null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw type;
						}
					}
					array2[0] = typeFromHandle;
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(HorizontalLayoutGroup));
					if ((object)typeFromHandle2 != null)
					{
						nint num5 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1053 @ rdx_v81 (Il2CppClass<System.Type[]>)+40]");
						object obj6 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag4 = obj7 == null;
						Type type2 = typeFromHandle2;
						if (flag4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw type3;
						}
					}
					array2[1] = typeFromHandle2;
					GameObject gameObject2 = new GameObject("Row", array2);
					Transform transform = gameObject2.transform;
					transform.SetParent(content, worldPositionStays: false);
					HorizontalLayoutGroup component = gameObject2.GetComponent<HorizontalLayoutGroup>();
					component.spacing = 8f;
					component.childControlHeight = true;
					component.childControlWidth = true;
					component.childForceExpandHeight = false;
					component.childForceExpandWidth = false;
					component.childAlignment = TextAnchor.UpperLeft;
					Transform row = gameObject2.transform;
					LayoutElement bullet = TooltipPanel.NewBullet(row, fontSize, (Color)(&color));
					Transform parent = gameObject2.transform;
					color2 = textColor;
					num3 = fontSize;
					Text text7 = NewText("Body", parent, text6, fontSize, color3, font);
					GameObject gameObject3 = text7.gameObject;
					LayoutElement layoutElement = gameObject3.AddComponent<LayoutElement>();
					layoutElement.flexibleWidth = 1f;
					TooltipPanel.FitBulletToFirstLine(bullet, text7);
					obj4++;
					color = textColor;
					num6 = 1f;
					obj3 = obj4;
					continue;
				}
				color2 = textColor;
				num3 = titleFontSize;
				Text text8 = NewText("Title", content, text6, titleFontSize, color3, font);
				text8.fontStyle = FontStyle.Bold;
				Type[] array3 = new Type[3];
				Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				if ((object)typeFromHandle3 != null)
				{
					nint num7 = (nint)array3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1027 @ rdx_v53 (Il2CppClass<System.Type[]>)+40]");
					object obj8 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag5 = obj9 == null;
					StringSplitOptions stringSplitOptions = StringSplitOptions.None;
					Type type4 = typeFromHandle3;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						throw type5;
					}
				}
				array3[0] = typeFromHandle3;
				Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle4 != null)
				{
					nint num8 = (nint)array3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1144 @ rdx_v51 (Il2CppClass<System.Type[]>)+40]");
					object obj10 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag6 = obj11 == null;
					StringSplitOptions stringSplitOptions = StringSplitOptions.None;
					Type type6 = typeFromHandle4;
					if (flag6)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						throw type7;
					}
				}
				array3[1] = typeFromHandle4;
				Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
				if ((object)typeFromHandle5 != null)
				{
					nint num9 = (nint)array3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1231 @ rdx_v49 (Il2CppClass<System.Type[]>)+40]");
					object obj12 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag7 = obj13 == null;
					StringSplitOptions stringSplitOptions = StringSplitOptions.None;
					Type type8 = typeFromHandle5;
					if (flag7)
					{
						break;
					}
				}
				array3[2] = typeFromHandle5;
				GameObject gameObject4 = new GameObject("Divider", array3);
				Transform transform2 = gameObject4.transform;
				transform2.SetParent(content, worldPositionStays: false);
				LayoutElement component2 = gameObject4.GetComponent<LayoutElement>();
				component2.preferredHeight = 2f;
				Image component3 = gameObject4.GetComponent<Image>();
				component3.color = (Color)(&color);
				component3.raycastTarget = false;
				color = (Color)num10;
				color2 = (Color)num10;
				num6 = num10;
				num3 = 0;
			}
			obj4++;
			obj3 = obj4;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
		object obj14 = default;
		throw obj14;
	}

	private unsafe static Text NewText(string name, Transform parent, string value, int size, Color color, Font font)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_010f: Expected VT, but got Obj
		//IL_013d: Expected I, but got Obj
		//IL_014d: Expected Obj, but got I
		//IL_0207: Expected VT, but got Obj
		//IL_024f: Expected VT, but got Obj
		//IL_02a4: Expected Obj, but got I
		//IL_02ac: Expected VT, but got Obj
		//IL_02e1: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = value;
		int num = size;
		string text2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v157 @ rdx_v31 (Il2CppClass<System.Type[]>)+40]");
				text2 = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				text = value;
				num = size;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
				if ((object)typeFromHandle2 != null)
				{
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v333 @ rdx_v29 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					text = value;
					num = size;
					Type type2 = typeFromHandle2;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj4 = default;
						throw obj4;
					}
				}
				if (array.Length > 1)
				{
					array[1] = typeFromHandle2;
					GameObject gameObject = new GameObject(name, array);
					bool flag4 = (object)gameObject == null;
					text = (string)(object)array;
					num = 0;
					text2 = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						text = (string)(object)array;
						num = 0;
						text2 = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							transform.SetParent(parent, worldPositionStays: false);
							Text component = gameObject.GetComponent<Text>();
							bool flag6 = (object)component == null;
							text = null;
							num = 0;
							text2 = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag6)
							{
								component.text = value;
								component.fontSize = size;
								object obj5 = default;
								component.color = (Color)(&obj5);
								component.alignment = TextAnchor.UpperLeft;
								component.lineSpacing = 1.1f;
								component.supportRichText = true;
								component.horizontalOverflow = HorizontalWrapMode.Wrap;
								component.verticalOverflow = VerticalWrapMode.Overflow;
								component.raycastTarget = false;
								UnityEngine.Object obj6 = default;
								if (obj6 != null)
								{
									component.font = (Font)obj6;
								}
								return component;
							}
						}
					}
					goto IL_0387;
				}
			}
			return (Text)(object)new IndexOutOfRangeException();
		}
		goto IL_0387;
		IL_0387:
		throw new NullReferenceException();
	}

	public ModeRuleHint()
	{
		//IL_001c: Expected VT, but got I4
		_ = 1065353216;
		panelOffset = (Vector2)1106247680;
		_ = 3253731328L;
		titleFontSize = 26;
		fontSize = 21;
		Color color = default;
		panelColor = color;
		borderColor = color;
		textColor = color;
		normalAlpha = 0.6f;
		hoverAlpha = 1f;
		hideFadeSeconds = 0.25f;
		bulletColor = color;
	}
}
