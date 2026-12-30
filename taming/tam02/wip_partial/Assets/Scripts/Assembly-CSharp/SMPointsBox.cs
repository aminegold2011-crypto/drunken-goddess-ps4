using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class SMPointsBox : MonoBehaviour
{
	[SerializeField]
	private Color backgroundColor;

	[SerializeField]
	private float cornerRadius = 12f;

	[SerializeField]
	private int fontSize = 30;

	[SerializeField]
	private Color textColor;

	[Tooltip("Text alignment inside the box")]
	[SerializeField]
	private TextAnchor alignment;

	[SerializeField]
	private float textPadding;

	private Text text;

	private int points;

	private unsafe void Awake()
	{
		//IL_06c6: Expected Obj, but got I4
		//IL_00b7: Expected VT, but got Ref
		//IL_00bf: Expected I, but got Obj
		//IL_00ff: Expected VT, but got Obj
		//IL_011b: Expected Obj, but got I4
		//IL_009b: Expected Obj, but got I
		//IL_01e8: Expected Obj, but got I4
		//IL_0166: Expected I, but got Obj
		//IL_0176: Expected Obj, but got I
		//IL_01a0: Expected Obj, but got I4
		//IL_01b0: Expected Obj, but got I
		//IL_021c: Expected VT, but got Obj
		//IL_02df: Expected Obj, but got I4
		//IL_025d: Expected I, but got Obj
		//IL_026d: Expected Obj, but got I
		//IL_0297: Expected Obj, but got I4
		//IL_02a7: Expected Obj, but got I
		//IL_0334: Expected Obj, but got I4
		//IL_033c: Expected I4, but got Obj
		//IL_0378: Expected Obj, but got I4
		//IL_0380: Expected I4, but got Obj
		//IL_075f: Expected Obj, but got I4
		//IL_0767: Expected I4, but got Obj
		//IL_07ab: Expected I, but got Obj
		//IL_07cb: Expected F4, but got I
		//IL_042b: Expected Obj, but got I4
		//IL_0487: Expected Obj, but got I4
		//IL_04a2: Expected Obj, but got I4
		//IL_04b8: Expected I, but got Obj
		//IL_04e1: Expected VT, but got Ref
		//IL_04fb: Expected Obj, but got I4
		//IL_0503: Expected Obj, but got Ref
		//IL_053c: Expected Obj, but got I4
		//IL_054f: Expected Obj, but got I4
		//IL_0587: Expected Obj, but got I4
		//IL_0599: Expected Obj, but got I4
		//IL_05d1: Expected Obj, but got I4
		//IL_05e3: Expected Obj, but got I4
		//IL_0638: Expected Obj, but got I4
		GameObject gameObject = base.gameObject;
		bool flag = (object)gameObject == null;
		string text = null;
		NullReferenceException ex;
		if (!flag)
		{
			Image component = gameObject.GetComponent<Image>();
			bool flag2 = component == null;
			bool flag3 = !flag2;
			Image image = component;
			text = null;
			bool flag5;
			if (!flag3)
			{
				GameObject gameObject2 = base.gameObject;
				bool flag4 = (object)gameObject2 == null;
				flag5 = false;
				text = null;
				if (flag4)
				{
					goto IL_0655;
				}
				Image image2 = gameObject2.AddComponent<Image>();
				image = image2;
				text = (string)0;
			}
			float num = cornerRadius;
			RoundedSprite.Apply(image, cornerRadius);
			bool flag6 = (object)image == null;
			object obj = 0;
			flag5 = false;
			if (!flag6)
			{
				Vector2 vector = (Vector2)backgroundColor;
				Vector2 vector2 = default;
				image.color = (Color)(&vector2);
				nint num2 = (nint)image;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v393 @ r8_v7 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
				flag5 = false;
				image.raycastTarget = false;
				Type[] array = new Type[2];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag7 = array == null;
				obj = 0;
				text = null;
				if (!flag7)
				{
					bool flag8 = (object)typeFromHandle == null;
					string text2 = null;
					Type typeFromHandle2 = typeof(RectTransform);
					SMPointsBox sMPointsBox;
					if (!flag8)
					{
						nint num3 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v431 @ rdx_v46 (Il2CppClass<System.Type[]>)+40]");
						text2 = (string)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj2 = default;
						bool flag9 = obj2 == null;
						typeFromHandle2 = typeFromHandle;
						obj = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v431 @ rdx_v46 (Il2CppClass<System.Type[]>)+40]");
						string text3 = (string)0;
						Type type = typeFromHandle;
						sMPointsBox = this;
						if (flag9)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type2 = default;
							throw type2;
						}
					}
					bool flag10 = array.Length <= 0;
					obj = 0;
					sMPointsBox = this;
					if (!flag10)
					{
						array[0] = typeFromHandle;
						Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
						bool flag11 = (object)typeFromHandle3 == null;
						text2 = null;
						typeFromHandle2 = typeof(Text);
						if (!flag11)
						{
							nint num4 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v582 @ rdx_v44 (Il2CppClass<System.Type[]>)+40]");
							text2 = (string)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj3 = default;
							bool flag12 = obj3 == null;
							typeFromHandle2 = typeFromHandle3;
							obj = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v582 @ rdx_v44 (Il2CppClass<System.Type[]>)+40]");
							string text4 = (string)0;
							Type type3 = typeFromHandle3;
							sMPointsBox = this;
							if (flag12)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								object obj4 = default;
								throw obj4;
							}
						}
						bool flag13 = array.Length <= 1;
						obj = 0;
						sMPointsBox = this;
						if (!flag13)
						{
							array[1] = typeFromHandle3;
							GameObject gameObject3 = new GameObject("Points", array);
							bool flag14 = (object)gameObject3 == null;
							obj = 0;
							flag5 = (byte)(int)array != 0;
							text = "Points";
							if (!flag14)
							{
								Transform transform = gameObject3.transform;
								bool flag15 = (object)transform == null;
								obj = 0;
								flag5 = (byte)(int)array != 0;
								sMPointsBox = this;
								if (!flag15)
								{
									bool flag16 = (object)transform.GetType() != typeof(RectTransform);
									Transform transform2 = null;
									if (!flag16)
									{
										transform2 = transform;
									}
									bool flag17 = (object)transform2 == null;
									obj = 0;
									flag5 = (byte)(int)array != 0;
									text = (string)(object)typeof(RectTransform);
									ex = (NullReferenceException)(object)transform;
									if (flag17)
									{
										goto IL_07f7;
									}
									Transform parent = base.transform;
									transform2.SetParent(parent, worldPositionStays: false);
									Vector2 vector3 = default;
									((RectTransform)transform2).anchorMin = vector3;
									nint num5 = (nint)typeof(Vector2);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v725 @ rax_v43 (Il2CppClass<UnityEngine.Vector2>)+B8]");
									nint num6 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v726 @ rcx_v36 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
									num = 0f;
									((RectTransform)transform2).anchorMax = vector3;
									((RectTransform)transform2).offsetMin = vector3;
									((RectTransform)transform2).offsetMax = vector3;
									Text text5 = (this.text = gameObject3.GetComponent<Text>());
									bool flag18 = (object)this.text == null;
									obj = 0;
									vector = vector3;
									flag5 = false;
									text = (string)(object)text5;
									if (!flag18)
									{
										this.text.fontSize = fontSize;
										Text text6 = this.text;
										bool flag19 = (object)this.text == null;
										obj = 0;
										vector = vector3;
										flag5 = false;
										text = (string)fontSize;
										if (!flag19)
										{
											nint num7 = (nint)text6;
											vector = (Vector2)textColor;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v756 @ r8_v20 (Il2CppClass<UnityEngine.UI.Text>)+2B0]");
											flag5 = false;
											this.text.color = (Color)(&vector2);
											bool flag20 = (object)this.text == null;
											obj = 0;
											text = (string)(&vector2);
											if (!flag20)
											{
												this.text.alignment = alignment;
												bool flag21 = (object)this.text == null;
												obj = 0;
												flag5 = false;
												text = (string)alignment;
												if (!flag21)
												{
													this.text.horizontalOverflow = HorizontalWrapMode.Overflow;
													bool flag22 = (object)this.text == null;
													obj = 0;
													flag5 = false;
													text = (string)1;
													if (!flag22)
													{
														this.text.verticalOverflow = VerticalWrapMode.Overflow;
														bool flag23 = (object)this.text == null;
														obj = 0;
														flag5 = false;
														text = (string)1;
														if (!flag23)
														{
															this.text.raycastTarget = false;
															Action value = Refresh;
															LanguageManager.OnLanguageChanged += value;
															Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 551 Invalid \"Jump target not found in method: 0x1805B40C0\"");
															obj = 0;
															flag5 = false;
															text2 = null;
															typeFromHandle2 = (Type)(object)this;
															SMPointsBox sMPointsBox2 = default;
															sMPointsBox = sMPointsBox2;
															goto IL_06ff;
														}
													}
												}
											}
										}
									}
								}
								else
								{
									Transform transform3 = sMPointsBox.transform;
									text = null;
								}
							}
							goto IL_0655;
						}
					}
					goto IL_06ff;
				}
			}
		}
		goto IL_0655;
		IL_0655:
		ex = new NullReferenceException();
		goto IL_07f7;
		IL_07f7:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		return;
		IL_06ff:
		throw new IndexOutOfRangeException();
	}

	private void OnDestroy()
	{
		Action value = Refresh;
		LanguageManager.OnLanguageChanged -= value;
	}

	public void SetPoints(int value)
	{
		points = value;
		Refresh();
	}

	private void Refresh()
	{
		//IL_0058: Expected Obj, but got I4
		//IL_007e: Expected Obj, but got I4
		if (this.text != null)
		{
			Font currentFont = LanguageManager.GetCurrentFont();
			bool flag = currentFont != null;
			bool flag2 = !flag;
			object obj = 0;
			if (!flag2)
			{
				this.text.font = currentFont;
				obj = 0;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			string text = $"{arg} pt";
			this.text.text = text;
		}
	}

	public SMPointsBox()
	{
		//IL_0048: Expected VT, but got I
		Color color = default;
		backgroundColor = color;
		alignment = TextAnchor.MiddleRight;
		textPadding = 20f;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		textColor = (Color)0;
	}
}
