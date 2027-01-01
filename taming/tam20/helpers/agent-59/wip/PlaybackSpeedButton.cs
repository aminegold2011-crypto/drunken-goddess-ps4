using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.UI;

[RequireComponent(typeof(CanvasGroup))]
public class PlaybackSpeedButton : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Speed")]
	[SerializeField]
	private float speed;

	[SerializeField]
	private KeyCode holdKey;

	[Header("Look (own button)")]
	[Tooltip("Icon and label tinted by on/off state (optional)")]
	[SerializeField]
	private Graphic[] tinted;

	[SerializeField]
	private Color offColor;

	[SerializeField]
	private Color onColor;

	[SerializeField]
	private float fadeSeconds;

	private static readonly Color DarkBrown;

	private static readonly Color Beige;

	private static readonly Color Gold;

	private static PlaybackSpeedButton instance;

	private CanvasGroup group;

	private bool fastOn;

	private bool hovered;

	[Header("Look (built button)")]
	[Tooltip("Filled by Create / the Tools menu. When set, these get the built-in brown/beige/gold colors")]
	[SerializeField]
	private Image fill;

	[SerializeField]
	private Image border;

	[Tooltip("Arrows and label")]
	[SerializeField]
	private Graphic[] content;

	public const float RoundRadius = 24f;

	public static float Scale
	{
		get
		{
			if (instance != null && BodyPoseController.CanFastForward)
			{
				PlaybackSpeedButton playbackSpeedButton = instance;
				if (playbackSpeedButton.fastOn || Input.GetKeyInt(playbackSpeedButton.holdKey))
				{
					PlaybackSpeedButton playbackSpeedButton2 = instance;
					return playbackSpeedButton2.speed;
				}
			}
			return 1f;
		}
	}

	private bool IsFast
	{
		get
		{
			if (fastOn)
			{
				return true;
			}
			return Input.GetKeyInt(holdKey);
		}
	}

	public unsafe static PlaybackSpeedButton Create(RectTransform panel, Sprite round = null, Sprite triangle = null)
	{
		//IL_00dc: Expected VT, but got I4
		//IL_0061: Expected F4, but got I
		//IL_0083: Expected VT, but got Ref
		//IL_0154: Expected VT, but got Obj
		//IL_017a: Expected VT, but got Obj
		//IL_009c: Expected F4, but got I
		//IL_0116: Expected VT, but got Ref
		//IL_01ad: Expected I, but got Obj
		//IL_01bd: Expected Obj, but got I
		//IL_01de: Expected VT, but got Obj
		//IL_022f: Expected VT, but got Obj
		//IL_025d: Expected I, but got Obj
		//IL_026d: Expected Obj, but got I
		//IL_02df: Expected VT, but got Obj
		//IL_030d: Expected I, but got Obj
		//IL_031d: Expected Obj, but got I
		//IL_038f: Expected VT, but got Obj
		//IL_03bd: Expected I, but got Obj
		//IL_03cd: Expected Obj, but got I
		//IL_045c: Expected I, but got Obj
		//IL_046d: Expected VT, but got Obj
		//IL_0475: Expected VT, but got Obj
		//IL_04a4: Expected I, but got Obj
		//IL_04ba: Expected VT, but got Obj
		//IL_04c2: Expected VT, but got Obj
		//IL_10ed: Expected I, but got Obj
		//IL_10fb: Expected I, but got Obj
		//IL_1103: Expected VT, but got Obj
		//IL_05a2: Expected I, but got Obj
		//IL_05b9: Expected Obj, but got I
		//IL_05c2: Expected VT, but got I4
		//IL_05d0: Expected VT, but got Obj
		//IL_0632: Expected I, but got Obj
		//IL_0649: Expected Obj, but got I
		//IL_0652: Expected VT, but got I4
		//IL_065a: Expected VT, but got Obj
		//IL_06b2: Expected I, but got Obj
		//IL_06d3: Expected VT, but got Obj
		//IL_06dc: Expected VT, but got Obj
		//IL_111f: Expected I, but got Obj
		//IL_113f: Expected F4, but got I
		//IL_1153: Expected I, but got Obj
		//IL_1163: Expected Obj, but got I
		//IL_116b: Expected VT, but got Obj
		//IL_1179: Expected VT, but got Obj
		//IL_0753: Expected I, but got Obj
		//IL_0774: Expected VT, but got Obj
		//IL_077d: Expected VT, but got Obj
		//IL_07ac: Expected I, but got Obj
		//IL_07ca: Expected VT, but got Obj
		//IL_07d2: Expected VT, but got Obj
		//IL_083f: Expected I, but got Obj
		//IL_0858: Expected Obj, but got VT
		//IL_0861: Expected VT, but got I4
		//IL_0869: Expected VT, but got Obj
		//IL_0898: Expected I, but got Obj
		//IL_08b7: Expected VT, but got I4
		//IL_08bf: Expected VT, but got Obj
		//IL_093a: Expected VT, but got Obj
		//IL_0952: Expected I, but got Obj
		//IL_0971: Expected VT, but got I4
		//IL_097f: Expected VT, but got Obj
		//IL_09b2: Expected I, but got Obj
		//IL_09c2: Expected Obj, but got I
		//IL_09e0: Expected I, but got Obj
		//IL_09fa: Expected VT, but got I4
		//IL_0a53: Expected VT, but got Obj
		//IL_0a81: Expected I, but got Obj
		//IL_0a91: Expected Obj, but got I
		//IL_0aaf: Expected I, but got Obj
		//IL_0ac9: Expected VT, but got I4
		//IL_0b3f: Expected I, but got Obj
		//IL_0b61: Expected VT, but got Obj
		//IL_0b69: Expected VT, but got Obj
		//IL_0b98: Expected I, but got Obj
		//IL_0bbf: Expected VT, but got Obj
		//IL_0bc7: Expected VT, but got Obj
		//IL_1213: Expected I, but got Obj
		//IL_1232: Expected I, but got Obj
		//IL_123a: Expected VT, but got Obj
		//IL_0cb6: Expected VT, but got Obj
		//IL_0ce0: Expected Obj, but got I
		//IL_0ce9: Expected VT, but got Obj
		//IL_125c: Expected I, but got Obj
		//IL_1276: Expected VT, but got I4
		//IL_0d45: Expected I, but got Obj
		//IL_0d55: Expected VT, but got I
		//IL_0d84: Expected I, but got Obj
		//IL_0d9b: Expected Obj, but got I
		//IL_0da3: Expected VT, but got Obj
		//IL_0df2: Expected I, but got Obj
		//IL_0e0c: Expected Obj, but got I4
		//IL_0e1a: Expected VT, but got Obj
		//IL_0e30: Expected I, but got Obj
		//IL_0e40: Expected Obj, but got I
		//IL_0e5e: Expected I, but got Obj
		//IL_0ec1: Expected I, but got Obj
		//IL_0ed1: Expected Obj, but got I
		//IL_0ef4: Expected I, but got Obj
		//IL_0f57: Expected I, but got Obj
		//IL_0f67: Expected Obj, but got I
		//IL_0f8a: Expected I, but got Obj
		bool flag = round == null;
		bool flag2 = !flag;
		Sprite sprite = round;
		float num2 = default;
		Vector2 vector = default;
		if (!flag2)
		{
			Texture2D texture = MakeRoundedTexture();
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F454B0]");
			float num = 0f;
			uint extrude = default;
			SpriteMeshType meshType = default;
			Vector4 vector2 = default;
			Sprite sprite2 = Sprite.Create(texture, (Rect)(&num2), vector, 100f, extrude, meshType, vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F454B0]");
			num2 = 0f;
			float num3 = 100f;
			Vector2 vector3 = vector;
			sprite = sprite2;
		}
		bool flag3 = triangle == null;
		bool flag4 = !flag3;
		Vector2 vector4 = (Vector2)0;
		Sprite sprite3 = triangle;
		if (!flag4)
		{
			Texture2D texture2 = MakeTriangleTexture();
			Sprite sprite4 = Sprite.Create(texture2, (Rect)(&num2), vector, 100f);
			float num3 = 100f;
			Vector2 vector3 = vector;
			vector4 = vector;
			sprite3 = sprite4;
		}
		Type[] array = new Type[4];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag5 = array == null;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag5)
		{
			goto IL_100a;
		}
		if ((object)typeFromHandle != null)
		{
			nint num4 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v643 @ rdx_v127 (Il2CppClass<System.Type[]>)+40]");
			text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			bool flag6 = obj == null;
			runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
			if (flag6)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				Type type = default;
				throw type;
			}
		}
		if (array.Length > 0)
		{
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
			if ((object)typeFromHandle2 != null)
			{
				nint num5 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v993 @ rdx_v125 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag7 = obj3 == null;
				Type type2 = typeFromHandle2;
				if (flag7)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			if (array.Length > 1)
			{
				array[1] = typeFromHandle2;
				Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle3 != null)
				{
					nint num6 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1132 @ rdx_v123 (Il2CppClass<System.Type[]>)+40]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj5 = default;
					bool flag8 = obj5 == null;
					Type type4 = typeFromHandle3;
					if (flag8)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type5 = default;
						throw type5;
					}
				}
				if (array.Length > 2)
				{
					array[2] = typeFromHandle3;
					Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Button));
					if ((object)typeFromHandle4 != null)
					{
						nint num7 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1222 @ rdx_v121 (Il2CppClass<System.Type[]>)+40]");
						object obj6 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj7 = default;
						bool flag9 = obj7 == null;
						Type type6 = typeFromHandle4;
						if (flag9)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type7 = default;
							throw type7;
						}
					}
					if (array.Length > 3)
					{
						array[3] = typeFromHandle4;
						GameObject gameObject = new GameObject("PlaybackSpeedButton", array);
						bool flag10 = (object)gameObject == null;
						nint num8 = unchecked((nint)null);
						text = "PlaybackSpeedButton";
						vector4 = (Vector2)array;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag10)
						{
							Transform transform = gameObject.transform;
							bool flag11 = (object)transform == null;
							num8 = unchecked((nint)null);
							text = (string)(object)typeof(RectTransform);
							vector4 = (Vector2)array;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag11)
							{
								bool flag12 = (object)transform.GetType() != typeof(RectTransform);
								Transform transform2 = null;
								if (!flag12)
								{
									transform2 = transform;
								}
								bool flag13 = (object)transform2 == null;
								num8 = unchecked((nint)null);
								nint num9 = (nint)typeof(RectTransform);
								vector4 = (Vector2)array;
								if (flag13)
								{
									goto IL_12f2;
								}
								transform2.SetParent(panel, worldPositionStays: false);
								transform2.SetAsLastSibling();
								((RectTransform)transform2).anchorMax = vector;
								((RectTransform)transform2).anchorMin = vector;
								((RectTransform)transform2).pivot = vector;
								((RectTransform)transform2).sizeDelta = vector;
								((RectTransform)transform2).anchoredPosition = vector;
								Image component = gameObject.GetComponent<Image>();
								bool flag14 = (object)component == null;
								num8 = unchecked((nint)null);
								float num = -66f;
								Vector2 vector3 = vector;
								text = (string)0;
								vector4 = (Vector2)0;
								runtimeTypeHandle = (RuntimeTypeHandle)typeof(PlaybackSpeedButton);
								if (!flag14)
								{
									component.sprite = sprite;
									component.type = Image.Type.Sliced;
									component.pixelsPerUnitMultiplier = 1f;
									Button component2 = gameObject.GetComponent<Button>();
									bool flag15 = (object)component2 == null;
									num8 = unchecked((nint)null);
									num = 1f;
									vector3 = vector;
									text = (string)0;
									vector4 = (Vector2)0;
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
									if (!flag15)
									{
										component2.targetGraphic = component;
										component2.transition = Selectable.Transition.None;
										Image image = NewImage("Fill", (RectTransform)transform2, sprite);
										bool flag16 = (object)image == null;
										num8 = unchecked((nint)null);
										num = 1f;
										vector3 = vector;
										text = (string)(object)transform2;
										vector4 = (Vector2)sprite;
										runtimeTypeHandle = (RuntimeTypeHandle)"Fill";
										if (!flag16)
										{
											RectTransform rectTransform = image.rectTransform;
											nint num10 = (nint)typeof(Vector2);
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v437 @ rcx_v67 (Il2CppClass<UnityEngine.Vector2>)+B8]");
											nint num11 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v409 @ rdx_v58 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
											num = 0f;
											bool flag17 = (object)rectTransform == null;
											num8 = unchecked((nint)null);
											vector3 = vector;
											text = (string)num11;
											vector4 = (Vector2)sprite;
											runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
											if (!flag17)
											{
												rectTransform.anchorMin = vector;
												rectTransform.anchorMax = vector;
												rectTransform.offsetMin = vector;
												rectTransform.offsetMax = vector;
												Image image2 = NewImage("Arrow1", (RectTransform)transform2, sprite3);
												Image image3 = NewImage("Arrow2", (RectTransform)transform2, sprite3);
												bool flag18 = (object)image2 == null;
												num8 = unchecked((nint)null);
												num = -2.5f;
												vector3 = vector;
												text = (string)(object)transform2;
												vector4 = (Vector2)sprite3;
												runtimeTypeHandle = (RuntimeTypeHandle)"Arrow2";
												if (!flag18)
												{
													RectTransform rectTransform2 = image2.rectTransform;
													bool flag19 = (object)rectTransform2 == null;
													num8 = unchecked((nint)null);
													num = -2.5f;
													vector3 = vector;
													text = null;
													vector4 = (Vector2)sprite3;
													runtimeTypeHandle = (RuntimeTypeHandle)image2;
													if (!flag19)
													{
														rectTransform2.anchorMax = vector;
														rectTransform2.anchorMin = vector;
														rectTransform2.pivot = vector;
														rectTransform2.anchoredPosition = vector;
														rectTransform2.sizeDelta = vector;
														bool flag20 = (object)image3 == null;
														num8 = unchecked((nint)null);
														num = -2.5f;
														vector3 = vector;
														text = (string)vector;
														vector4 = (Vector2)0;
														runtimeTypeHandle = (RuntimeTypeHandle)rectTransform2;
														if (!flag20)
														{
															RectTransform rectTransform3 = image3.rectTransform;
															bool flag21 = (object)rectTransform3 == null;
															num8 = unchecked((nint)null);
															num = -2.5f;
															vector3 = vector;
															text = null;
															vector4 = (Vector2)0;
															runtimeTypeHandle = (RuntimeTypeHandle)image3;
															if (!flag21)
															{
																rectTransform3.anchorMax = vector;
																rectTransform3.anchorMin = vector;
																rectTransform3.pivot = vector;
																rectTransform3.anchoredPosition = vector;
																rectTransform3.sizeDelta = vector;
																Type[] array2 = new Type[2];
																Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																bool flag22 = array2 == null;
																num8 = unchecked((nint)null);
																num = -2.5f;
																vector3 = vector;
																text = null;
																vector4 = (Vector2)0;
																runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
																if (!flag22)
																{
																	if ((object)typeFromHandle5 != null)
																	{
																		nint num12 = (nint)array2;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1793 @ rdx_v119 (Il2CppClass<System.Type[]>)+40]");
																		object obj8 = 0;
																		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																		object obj9 = default;
																		bool flag23 = obj9 == null;
																		num8 = unchecked((nint)null);
																		num = -2.5f;
																		vector3 = vector;
																		vector4 = (Vector2)0;
																		Type type8 = typeFromHandle5;
																		if (flag23)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																			Type type9 = default;
																			throw type9;
																		}
																	}
																	if (array2.Length > 0)
																	{
																		array2[0] = typeFromHandle5;
																		Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
																		if ((object)typeFromHandle6 != null)
																		{
																			nint num13 = (nint)array2;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1821 @ rdx_v117 (Il2CppClass<System.Type[]>)+40]");
																			object obj10 = 0;
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																			object obj11 = default;
																			bool flag24 = obj11 == null;
																			num8 = unchecked((nint)null);
																			num = -2.5f;
																			vector3 = vector;
																			vector4 = (Vector2)0;
																			Type type10 = typeFromHandle6;
																			if (flag24)
																			{
																				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																				Image image4 = default;
																				throw image4;
																			}
																		}
																		if (array2.Length > 1)
																		{
																			array2[1] = typeFromHandle6;
																			GameObject gameObject2 = new GameObject("Label", array2);
																			bool flag25 = (object)gameObject2 == null;
																			num8 = unchecked((nint)null);
																			num = -2.5f;
																			vector3 = vector;
																			text = "Label";
																			vector4 = (Vector2)array2;
																			runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
																			if (!flag25)
																			{
																				Transform transform3 = gameObject2.transform;
																				bool flag26 = (object)transform3 == null;
																				num8 = unchecked((nint)null);
																				num = -2.5f;
																				vector3 = vector;
																				text = (string)(object)typeof(RectTransform);
																				vector4 = (Vector2)array2;
																				runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
																				if (!flag26)
																				{
																					bool flag27 = (object)transform3.GetType() != typeof(RectTransform);
																					Transform transform4 = null;
																					if (!flag27)
																					{
																						transform4 = transform3;
																					}
																					bool flag28 = (object)transform4 == null;
																					num8 = unchecked((nint)null);
																					num = -2.5f;
																					vector3 = vector;
																					num9 = (nint)typeof(RectTransform);
																					vector4 = (Vector2)array2;
																					if (flag28)
																					{
																						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																						goto IL_12f2;
																					}
																					transform4.SetParent(transform2, worldPositionStays: false);
																					((RectTransform)transform4).anchorMax = vector;
																					((RectTransform)transform4).anchorMin = vector;
																					((RectTransform)transform4).pivot = vector;
																					((RectTransform)transform4).anchoredPosition = vector;
																					((RectTransform)transform4).sizeDelta = vector;
																					Text component3 = gameObject2.GetComponent<Text>();
																					Font currentFont = LanguageManager.GetCurrentFont();
																					bool flag29 = currentFont == null;
																					Font font = currentFont;
																					text = null;
																					runtimeTypeHandle = (RuntimeTypeHandle)currentFont;
																					if (flag29)
																					{
																						Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
																						font = builtinResource;
																						text = (string)0;
																						runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
																					}
																					bool flag30 = (object)component3 == null;
																					num8 = unchecked((nint)null);
																					num = -2.5f;
																					vector3 = vector;
																					vector4 = (Vector2)0;
																					if (!flag30)
																					{
																						component3.font = font;
																						component3.fontSize = 26;
																						component3.alignment = TextAnchor.MiddleCenter;
																						component3.horizontalOverflow = HorizontalWrapMode.Overflow;
																						component3.raycastTarget = false;
																						nint num14 = (nint)component3;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1958 @ r8_v61 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
																						vector4 = (Vector2)0;
																						component3.text = "x2";
																						PlaybackSpeedButton playbackSpeedButton = gameObject.AddComponent<PlaybackSpeedButton>();
																						bool flag31 = (object)playbackSpeedButton == null;
																						num8 = unchecked((nint)null);
																						num = -2.5f;
																						vector3 = vector;
																						text = (string)0;
																						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
																						if (!flag31)
																						{
																							playbackSpeedButton.border = component;
																							playbackSpeedButton.fill = image;
																							Graphic[] array3 = new Graphic[3];
																							bool flag32 = array3 == null;
																							num8 = unchecked((nint)null);
																							num = -2.5f;
																							vector3 = vector;
																							text = (string)3;
																							runtimeTypeHandle = (RuntimeTypeHandle)typeof(Graphic[]);
																							if (!flag32)
																							{
																								nint num15 = (nint)array3;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1967 @ rdx_v106 (Il2CppClass<UnityEngine.UI.Graphic[]>)+40]");
																								object obj12 = 0;
																								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																								object obj13 = default;
																								bool flag33 = obj13 == null;
																								num8 = unchecked((nint)null);
																								num = -2.5f;
																								vector3 = vector;
																								Image image5 = image2;
																								if (!flag33)
																								{
																									if (array3.Length > 0)
																									{
																										array3[0] = image2;
																										nint num16 = (nint)array3;
																										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1972 @ rdx_v109 (Il2CppClass<UnityEngine.UI.Graphic[]>)+40]");
																										object obj14 = 0;
																										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																										object obj15 = default;
																										bool flag34 = obj15 == null;
																										num8 = unchecked((nint)null);
																										num = -2.5f;
																										vector3 = vector;
																										Image image6 = image3;
																										if (flag34)
																										{
																											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																											Text text2 = default;
																											throw text2;
																										}
																										if (array3.Length > 1)
																										{
																											array3[1] = image3;
																											nint num17 = (nint)array3;
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1977 @ rdx_v112 (Il2CppClass<UnityEngine.UI.Graphic[]>)+40]");
																											object obj16 = 0;
																											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																											object obj17 = default;
																											bool flag35 = obj17 == null;
																											num8 = unchecked((nint)null);
																											num = -2.5f;
																											vector3 = vector;
																											Text text3 = component3;
																											if (flag35)
																											{
																												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																												object obj18 = default;
																												throw obj18;
																											}
																											if (array3.Length > 2)
																											{
																												array3[2] = component3;
																												playbackSpeedButton.content = array3;
																												playbackSpeedButton.ApplyColors(1f);
																												return playbackSpeedButton;
																											}
																										}
																									}
																									goto IL_1059;
																								}
																								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																								Image image7 = default;
																								throw image7;
																							}
																						}
																					}
																				}
																			}
																			goto IL_100a;
																		}
																	}
																	goto IL_1059;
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
						goto IL_100a;
					}
				}
			}
		}
		goto IL_1059;
		IL_100a:
		throw new NullReferenceException();
		IL_12f2:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		goto IL_1059;
		IL_1059:
		return (PlaybackSpeedButton)(object)new IndexOutOfRangeException();
	}

	private void Awake()
	{
		//IL_0026: Expected Obj, but got I4
		instance = this;
		CanvasGroup component = GetComponent<CanvasGroup>();
		group = component;
		int num = PlayerPrefs.GetInt("PlaybackFast", 0);
		object obj = num - 1;
		bool flag = obj == null;
		fastOn = flag;
		Button component2 = GetComponent<Button>();
		if (component2 != null)
		{
			UnityAction call = Toggle;
			component2.m_OnClick.AddListener(call);
		}
		group.alpha = 0f;
		group.interactable = false;
		group.blocksRaycasts = false;
	}

	private void OnDestroy()
	{
		if (instance == this)
		{
			instance = null;
		}
	}

	public void Toggle()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A733C]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		bool flag = !fastOn;
		fastOn = flag;
		bool value = !fastOn;
		PlayerPrefs.SetInt("PlaybackFast", value ? 1 : 0);
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		hovered = true;
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		hovered = false;
	}

	private unsafe void Update()
	{
		//IL_0043: Expected F4, but got I4
		//IL_01c8: Unknown result type (might be due to invalid IL or missing references)
		//IL_01cd: Expected Obj, but got Unknown
		//IL_01d5: Invalid comparison between F4 and Obj
		//IL_0165: Expected VT, but got Ref
		float alpha = group.alpha;
		float num = ((~(BodyPoseController.CanFastForward ? 1u : 0u) != 0) ? 0f : 1f);
		float unscaledDeltaTime = Time.unscaledDeltaTime;
		bool flag = !(0.01f < fadeSeconds);
		float num2 = 0.01f;
		if (!flag)
		{
			num2 = fadeSeconds;
		}
		float num3 = num - alpha;
		float num4 = unscaledDeltaTime / num2;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj = num3 & 0;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num4) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
		{
			float num5 = num - alpha;
			float num6 = ((num5 < 0f) ? (-1f) : 1f);
			float num7 = num6 * num4;
			num = num7 + alpha;
		}
		group.alpha = num;
		group.interactable = BodyPoseController.CanFastForward;
		group.blocksRaycasts = BodyPoseController.CanFastForward;
		if (!BodyPoseController.CanFastForward)
		{
			hovered = BodyPoseController.CanFastForward;
		}
		float unscaledDeltaTime2 = Time.unscaledDeltaTime;
		float num8 = unscaledDeltaTime2 * -14f;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3430");
		float num9 = 1f - num8;
		ApplyColors(num9);
		if (hovered)
		{
		}
		Transform transform = base.transform;
		Transform transform2 = base.transform;
		Vector3 localScale = transform2.localScale;
		if (0f > num9 || num9 > 1f)
		{
		}
		Vector3 vector = default;
		transform.localScale = (Vector3)(&vector);
	}

	private unsafe void ApplyColors(float t)
	{
		//IL_0085: Expected Obj, but got I4
		//IL_034e: Expected VT, but got Ref
		//IL_0362: Expected VT, but got Ref
		//IL_0219: Expected Obj, but got I4
		//IL_022a: Expected Obj, but got I4
		//IL_0233: Expected Obj, but got I4
		//IL_02e2: Unknown result type (might be due to invalid IL or missing references)
		//IL_02e7: Expected Obj, but got Unknown
		//IL_00d8: Expected I, but got Obj
		//IL_0387: Expected VT, but got Ref
		//IL_0390: Unknown result type (might be due to invalid IL or missing references)
		//IL_0395: Expected Obj, but got Unknown
		bool flag;
		if (fastOn)
		{
			flag = true;
		}
		else
		{
			bool keyInt = Input.GetKeyInt(holdKey);
			flag = keyInt;
		}
		if (!(fill != null))
		{
			if (flag)
			{
			}
			if (tinted == null)
			{
				return;
			}
			Graphic[] array = tinted;
			object obj = 0;
			while ((nint)obj < array.Length)
			{
				UnityEngine.Object obj2 = array[obj];
				if (array[obj] != null)
				{
					nint num = (nint)obj2;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v974 @ r8_v34 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
				}
				obj++;
			}
			return;
		}
		Color color;
		if (flag)
		{
			color = Gold;
		}
		else
		{
			if (hovered)
			{
			}
			color = ((!hovered) ? DarkBrown : DarkBrown);
		}
		Color color2 = fill.color;
		if (0f > t || !(t > 1f))
		{
		}
		fill.color = (Color)(&color);
		Color color3 = border.color;
		if (0f > t || !(t > 1f))
		{
		}
		float num2 = default;
		border.color = (Color)(&num2);
		Graphic[] array2 = content;
		bool flag2 = 0f < t;
		float num3 = 0f - t;
		bool flag3 = num3 == 0f;
		bool flag4 = !flag2;
		bool flag5 = !flag3;
		object obj3 = flag5 & flag4;
		float num5 = default;
		float num4 = num5;
		object obj4 = 0;
		object obj5 = 0;
		while ((nint)obj4 < array2.Length)
		{
			Color color4 = array2[obj5].color;
			if (obj3 != null || !(t > 1f))
			{
			}
			array2[obj5].color = (Color)(&num4);
			obj5++;
			obj4 = obj5;
		}
	}

	private static Image NewImage(string name, RectTransform parent, Sprite sprite)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_0042: Expected VT, but got Obj
		//IL_0075: Expected I, but got Obj
		//IL_0085: Expected Obj, but got I
		//IL_00ae: Expected VT, but got Obj
		//IL_00ff: Expected VT, but got Obj
		//IL_012d: Expected I, but got Obj
		//IL_013d: Expected Obj, but got I
		//IL_01db: Expected I, but got Obj
		//IL_01eb: Expected VT, but got Obj
		//IL_0222: Expected I, but got Obj
		//IL_022f: Expected VT, but got Obj
		//IL_027a: Expected I, but got Obj
		//IL_0280: Expected Obj, but got I
		//IL_0288: Expected VT, but got Obj
		//IL_029e: Expected I, but got Obj
		//IL_02fe: Expected VT, but got Obj
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Sprite sprite2 = sprite;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v172 @ rdx_v27 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				sprite2 = sprite;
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
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v367 @ rdx_v25 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					sprite2 = sprite;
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
					sprite2 = (Sprite)(object)array;
					nint num3 = unchecked((nint)null);
					text = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						sprite2 = (Sprite)(object)array;
						num3 = unchecked((nint)null);
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							transform.SetParent(parent, worldPositionStays: false);
							Image component = gameObject.GetComponent<Image>();
							bool flag6 = (object)component == null;
							sprite2 = null;
							num3 = unchecked((nint)null);
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag6)
							{
								nint num4 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ r8_v7 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
								num3 = 0;
								component.raycastTarget = false;
								if (sprite != null)
								{
									bool flag7 = (object)sprite == null;
									sprite2 = null;
									text = null;
									runtimeTypeHandle = (RuntimeTypeHandle)sprite;
									if (flag7)
									{
										goto IL_036d;
									}
									float num5 = sprite.border.x - (float)Vector4.zeroVector;
									object obj6 = default;
									object obj5 = obj6 - obj6;
									object obj7 = obj6 - obj6;
									object obj8 = obj6 - obj6;
									object obj9 = obj5 * obj5;
									object obj10 = obj8 * obj8;
									float num6 = num5 * num5;
									object obj11 = obj7 * obj7;
									float num7 = (float)obj9 + num6;
									float num8 = num7 + (float)obj11;
									float num9 = num8 + (float)obj10;
									if (9.9999994E-11f > num9)
									{
										component.sprite = sprite;
									}
									else
									{
										component.sprite = sprite;
										component.type = Image.Type.Sliced;
										component.pixelsPerUnitMultiplier = 1f;
									}
								}
								return component;
							}
						}
					}
					goto IL_036d;
				}
			}
			return (Image)(object)new IndexOutOfRangeException();
		}
		goto IL_036d;
		IL_036d:
		throw new NullReferenceException();
	}

	private static void SetRound(Image image, Sprite round)
	{
		image.sprite = round;
		image.type = Image.Type.Sliced;
		image.pixelsPerUnitMultiplier = 1f;
	}

	private static void Stretch(RectTransform rt, float inset)
	{
		Vector2 vector = default;
		rt.anchorMin = vector;
		rt.anchorMax = vector;
		rt.offsetMin = vector;
		rt.offsetMax = vector;
	}

	private static void Place(RectTransform rt, Vector2 leftCenterOffset, Vector2 size)
	{
		Vector2 vector = default;
		rt.anchorMax = vector;
		rt.anchorMin = vector;
		rt.pivot = vector;
		rt.anchoredPosition = leftCenterOffset;
		rt.sizeDelta = size;
	}

	public static Texture2D MakeRoundedTexture()
	{
		//IL_002f: Expected Obj, but got I4
		//IL_0038: Expected Obj, but got I4
		//IL_026d: Expected Obj, but got I4
		//IL_0102: Unknown result type (might be due to invalid IL or missing references)
		//IL_0107: Expected Obj, but got Unknown
		//IL_0133: Unknown result type (might be due to invalid IL or missing references)
		//IL_0138: Expected Obj, but got Unknown
		//IL_0141: Unknown result type (might be due to invalid IL or missing references)
		//IL_0146: Expected Obj, but got Unknown
		bool mipChain = default;
		Texture2D texture2D = new Texture2D(64, 64, TextureFormat.RGBA32, mipChain);
		texture2D.wrapMode = TextureWrapMode.Clamp;
		Color32[] array = new Color32[4096];
		object obj = 0;
		object obj2 = 0;
		object obj4 = default;
		do
		{
			float num = (float)obj2 + 0.5f;
			object obj3 = 0;
			do
			{
				float num2 = (float)obj3 + 0.5f;
				if (24f > num2 || num2 > 40f)
				{
				}
				if (!(24f > num))
				{
					bool flag = !(num > 40f);
					float num3 = num;
					if (!flag)
					{
						num3 = 40f;
					}
				}
				else
				{
					float num3 = 24f;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804A2640");
				float num4 = 24f - (float)obj4;
				float num5 = num4 + 0.5f;
				if (0f > num5 || num5 > 1f)
				{
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvttss2si eax,xmm1\"");
				object obj5 = obj + obj3;
				if ((nint)obj5 < array.Length)
				{
					obj3++;
					_ = 65535;
					continue;
				}
				return (Texture2D)(object)new IndexOutOfRangeException();
			}
			while ((nint)obj3 < 64);
			obj2++;
			obj += 64;
		}
		while ((nint)obj < 4096);
		texture2D.SetPixels32(array);
		texture2D.Apply();
		return texture2D;
	}

	public static Texture2D MakeTriangleTexture()
	{
		//IL_01a2: Expected Obj, but got I4
		//IL_01ab: Expected Obj, but got I4
		//IL_0058: Expected F4, but got I4
		//IL_02b3: Unknown result type (might be due to invalid IL or missing references)
		//IL_02b8: Expected Obj, but got Unknown
		//IL_02c1: Expected Obj, but got I4
		//IL_00f6: Unknown result type (might be due to invalid IL or missing references)
		//IL_00fb: Expected Obj, but got Unknown
		//IL_0127: Unknown result type (might be due to invalid IL or missing references)
		//IL_012c: Expected Obj, but got Unknown
		//IL_0135: Unknown result type (might be due to invalid IL or missing references)
		//IL_013a: Expected Obj, but got Unknown
		bool mipChain = default;
		Texture2D texture2D = new Texture2D(64, 64, TextureFormat.RGBA32, mipChain);
		texture2D.wrapMode = TextureWrapMode.Clamp;
		Color32[] array = new Color32[4096];
		float num;
		if (!(0f > 1.25f))
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtss xmm9,xmm1\"");
			num = 0f;
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B36D8");
			num = 1.25f;
		}
		object obj = 0;
		object obj2 = 0;
		do
		{
			float num2 = (float)obj + 0.5f;
			float num3 = num2 - 32f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj3 = num3 & 0;
			object obj4 = 0;
			do
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm1,edx\"");
				float num4 = 0.5f * (1f / 64f);
				float num5 = 1f - num4;
				float num6 = num5 * 32f;
				float num7 = num6 - (float)obj3;
				float num8 = num7 / num;
				float num9 = num8 + 0.5f;
				if (0f > num9 || num9 > 1f)
				{
				}
				float num10 = 0.5f + 0.5f;
				if (0f > num10 || num10 > 1f)
				{
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvttss2si eax,xmm1\"");
				object obj5 = obj2 + obj4;
				if ((nint)obj5 < array.Length)
				{
					obj4++;
					_ = 65535;
					continue;
				}
				return (Texture2D)(object)new IndexOutOfRangeException();
			}
			while ((nint)obj4 < 64);
			obj++;
			obj2 += 64;
		}
		while ((nint)obj2 < 4096);
		texture2D.SetPixels32(array);
		texture2D.Apply();
		return texture2D;
	}

	public PlaybackSpeedButton()
	{
		//IL_0012: Expected VT, but got I
		//IL_002f: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45AB0]");
		offColor = (Color)0;
		speed = 2f;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45AD0]");
		onColor = (Color)0;
		holdKey = KeyCode.Space;
		fadeSeconds = 0.15f;
		base._002Ector();
	}

	static PlaybackSpeedButton()
	{
		Color color = default;
		DarkBrown = color;
		Beige = color;
		Gold = color;
	}
}
