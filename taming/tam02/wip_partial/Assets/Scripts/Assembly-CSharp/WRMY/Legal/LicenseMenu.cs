using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Legal
{
	public class LicenseMenu : MonoBehaviour
	{
		public Button openButton;

		public Text buttonLabel;

		[Header("Image button (same look as the other title menu items)")]
		public Image buttonNormal;

		public Image buttonHighlight;

		[Tooltip("PlayerPrefs \"Language\" order: JP, EN, KR, TC, SC")]
		public Sprite[] buttonSprites;

		public Sprite[] buttonHoverSprites;

		[Tooltip("Extra size per language for the button image (1 = image size), same order")]
		public float[] buttonScales;

		[Tooltip("Font for the Simplified Chinese window text (the scene's Chinese font shows nothing).")]
		public Font simplifiedChineseFont;

		public GameObject panel;

		public Text titleText;

		public Text bodyText;

		public ScrollRect scroll;

		public Button closeButton;

		public Button outsideButton;

		[Tooltip("EULA per language, in PlayerPrefs \"Language\" order: JP, EN, KR, TC, SC")]
		public TextAsset[] eula;

		public string labelKey;

		private int _lang;

		private readonly Dictionary<Text, FontStyle> _styles;

		private static int Language
		{
			get
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70EE]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				return PlayerPrefs.GetInt("Language", 0);
			}
		}

		private void Awake()
		{
			if (openButton != null)
			{
				Button button = openButton;
				UnityAction call = Open;
				button.onClick.AddListener(call);
			}
			if (closeButton != null)
			{
				Button button2 = closeButton;
				UnityAction call2 = Close;
				button2.onClick.AddListener(call2);
			}
			if (outsideButton != null)
			{
				Button button3 = outsideButton;
				UnityAction call3 = Close;
				button3.onClick.AddListener(call3);
			}
			if (panel != null)
			{
				panel.SetActive(value: false);
			}
		}

		private void Update()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70EE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			if (num != _lang)
			{
				Refresh();
			}
			if (panel != null && panel.activeSelf && PointerInput.RightPressedThisFrame && panel != null)
			{
				panel.SetActive(value: false);
			}
		}

		private unsafe void Refresh()
		{
			//IL_01c0: Expected Obj, but got I4
			//IL_00ea: Expected Obj, but got I4
			//IL_0258: Expected Obj, but got I4
			//IL_0670: Expected I, but got Obj
			//IL_0689: Expected F4, but got VT
			//IL_06d7: Expected Obj, but got I4
			//IL_06ec: Expected Obj, but got I
			//IL_0138: Expected F4, but got I4
			//IL_0708: Expected I, but got Obj
			//IL_0721: Expected F4, but got VT
			//IL_076f: Expected Obj, but got I4
			//IL_0784: Expected Obj, but got I
			//IL_01f9: Expected VT, but got Ref
			//IL_016a: Expected F4, but got I4
			//IL_04fc: Expected Obj, but got I4
			//IL_031e: Expected Obj, but got I4
			//IL_0291: Expected VT, but got Ref
			//IL_057a: Expected Obj, but got I4
			//IL_035f: Expected Obj, but got I4
			//IL_03a6: Expected Obj, but got I4
			//IL_0409: Expected Obj, but got I4
			//IL_07aa: Expected Obj, but got I4
			//IL_07e0: Expected VT, but got F4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70EE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int lang = PlayerPrefs.GetInt("Language", 0);
			_lang = lang;
			string text = LockerTexts.Get(labelKey);
			UnityEngine.Object obj = buttonLabel;
			Sprite[] array;
			UnityEngine.Object obj2;
			if (buttonLabel != null)
			{
				bool flag = (object)buttonLabel == null;
				array = null;
				obj2 = null;
				if (flag)
				{
					goto IL_05c6;
				}
				buttonLabel.text = text;
			}
			SetSprite(buttonNormal, buttonSprites);
			array = buttonHoverSprites;
			SetSprite(buttonHighlight, buttonHoverSprites);
			float num3;
			object obj3;
			if (buttonScales != null && _lang >= 0)
			{
				float[] array2 = buttonScales;
				if (_lang < array2.Length)
				{
					int lang2 = _lang;
					bool flag2 = _lang >= array2.Length;
					obj3 = 0;
					obj2 = buttonHighlight;
					if (flag2)
					{
						throw new IndexOutOfRangeException();
					}
					float num = array2[lang2];
					bool flag3 = !(array2[lang2] > 0f);
					float num2 = 0f;
					if (!flag3)
					{
						int lang3 = _lang;
						num3 = array2[lang3];
						num2 = 0f;
						goto IL_0653;
					}
				}
			}
			num3 = 1f;
			goto IL_0653;
			IL_0653:
			obj = buttonNormal;
			if (!(buttonNormal != null))
			{
				goto IL_0206;
			}
			bool flag4 = (object)buttonNormal == null;
			obj3 = 0;
			array = null;
			obj2 = null;
			float num6 = default;
			float num9 = default;
			if (!flag4)
			{
				RectTransform rectTransform = buttonNormal.rectTransform;
				nint num4 = (nint)typeof(Vector3);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v238 @ rcx_v50 (Il2CppClass<UnityEngine.Vector3>)+B8]");
				nint num5 = 0;
				float num2 = (float)Vector3.one;
				float num = num6 * num3;
				float num7 = (float)Vector3.one * num3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ rdx_v35 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
				float num8 = 0f * num3;
				bool flag5 = (object)rectTransform == null;
				obj3 = 0;
				array = null;
				obj = rectTransform;
				obj2 = (UnityEngine.Object)num5;
				if (!flag5)
				{
					rectTransform.localScale = (Vector3)(&num9);
					num7 = num6;
					goto IL_0206;
				}
			}
			goto IL_05c6;
			IL_0206:
			obj = buttonHighlight;
			if (buttonHighlight != null)
			{
				bool flag6 = (object)buttonHighlight == null;
				obj3 = 0;
				array = null;
				obj2 = null;
				if (!flag6)
				{
					RectTransform rectTransform2 = buttonHighlight.rectTransform;
					nint num10 = (nint)typeof(Vector3);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v239 @ rcx_v45 (Il2CppClass<UnityEngine.Vector3>)+B8]");
					nint num11 = 0;
					float num2 = (float)Vector3.one;
					float num = num6 * num3;
					float num7 = (float)Vector3.one * num3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v218 @ rdx_v32 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
					float num8 = 0f * num3;
					bool flag7 = (object)rectTransform2 == null;
					obj3 = 0;
					array = null;
					obj = rectTransform2;
					obj2 = (UnityEngine.Object)num11;
					if (!flag7)
					{
						rectTransform2.localScale = (Vector3)(&num9);
						num7 = num6;
						goto IL_02a3;
					}
				}
				goto IL_05c6;
			}
			goto IL_02a3;
			IL_04aa:
			obj = titleText;
			if (titleText != null)
			{
				bool flag8 = (object)titleText == null;
				obj3 = 0;
				array = null;
				obj2 = null;
				if (flag8)
				{
					goto IL_05c6;
				}
				titleText.text = text;
			}
			ApplyFont(buttonLabel);
			ApplyFont(titleText);
			ApplyFont(bodyText);
			obj = panel;
			if (!(panel != null))
			{
				return;
			}
			bool flag9 = (object)panel == null;
			obj3 = 0;
			array = null;
			obj2 = null;
			if (!flag9)
			{
				if (panel.activeSelf)
				{
					FillBody();
				}
				return;
			}
			goto IL_05c6;
			IL_05c6:
			throw new NullReferenceException();
			IL_02a3:
			if (buttonNormal != null)
			{
				obj = openButton;
				if (openButton != null)
				{
					bool flag10 = (object)openButton == null;
					obj3 = 0;
					array = null;
					obj2 = null;
					if (!flag10)
					{
						Transform transform = openButton.transform;
						bool flag11 = (object)buttonNormal == null;
						obj3 = 0;
						array = null;
						obj = transform;
						obj2 = null;
						if (!flag11)
						{
							RectTransform rectTransform3 = buttonNormal.rectTransform;
							bool flag12 = (object)rectTransform3 == null;
							obj3 = 0;
							array = null;
							obj = transform;
							obj2 = null;
							if (!flag12)
							{
								Vector2 sizeDelta = rectTransform3.sizeDelta;
								float num2 = (float)sizeDelta * num3;
								object obj4 = default;
								float num = (float)obj4 * num3;
								bool flag13 = (object)transform == null;
								obj3 = 0;
								array = null;
								obj = transform;
								obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
								if (!flag13)
								{
									bool flag14 = (object)transform.GetType() != typeof(RectTransform);
									UnityEngine.Object obj5 = null;
									if (!flag14)
									{
										obj5 = transform;
									}
									bool flag15 = (object)obj5 == null;
									obj3 = 0;
									array = null;
									obj = transform;
									obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
									if (!flag15)
									{
										bool flag16 = (object)transform.GetType() != typeof(RectTransform);
										RectTransform rectTransform4 = null;
										if (!flag16)
										{
											rectTransform4 = (RectTransform)transform;
										}
										rectTransform4.sizeDelta = (Vector2)num6;
										num2 = num6;
										goto IL_04aa;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
									return;
								}
							}
						}
					}
					goto IL_05c6;
				}
			}
			goto IL_04aa;
		}

		public void Open()
		{
			if (panel != null)
			{
				Refresh();
				FillBody();
				panel.SetActive(value: true);
				if (scroll != null)
				{
					Canvas.ForceUpdateCanvases();
					scroll.verticalNormalizedPosition = 1f;
				}
			}
		}

		public void Close()
		{
			if (panel != null)
			{
				panel.SetActive(value: false);
			}
		}

		private void SetSprite(Image image, Sprite[] sprites)
		{
			if (image != null && sprites != null)
			{
				UnityEngine.Object obj;
				if (_lang >= 0 && _lang < sprites.Length)
				{
					int lang = _lang;
					obj = sprites[lang];
				}
				else
				{
					obj = null;
				}
				if (obj == null && sprites.Length > 1)
				{
					obj = sprites[1];
				}
				if (obj != null)
				{
					image.sprite = (Sprite)obj;
					image.SetNativeSize();
				}
			}
		}

		private void FillBody()
		{
			if (!(bodyText != null))
			{
				return;
			}
			bool flag = eula == null;
			UnityEngine.Object obj = null;
			if (!flag)
			{
				bool flag2 = _lang < 0;
				obj = null;
				if (!flag2)
				{
					TextAsset[] array = eula;
					bool flag3 = _lang >= array.Length;
					obj = null;
					if (!flag3)
					{
						int lang = _lang;
						obj = array[lang];
					}
				}
			}
			if (obj == null && eula != null)
			{
				TextAsset[] array2 = eula;
				if (array2.Length > 1)
				{
					obj = array2[1];
				}
			}
			string text4;
			if (obj != null)
			{
				string text = ((TextAsset)obj).text;
				string text2 = text.TrimStart('\ufeff');
				string text3 = text2.Replace("\r", "");
				text4 = text3;
			}
			else
			{
				text4 = "";
			}
			bodyText.text = text4;
		}

		private void ApplyFont(Text text)
		{
			if (!(text != null))
			{
				return;
			}
			if (!_styles.ContainsKey(text))
			{
				FontStyle fontStyle = text.fontStyle;
				((Dictionary<object, System.Int32Enum>)(object)_styles)[(object)text] = (System.Int32Enum)fontStyle;
			}
			FontStyle fontStyle2 = _styles[text];
			if (_lang == 4 && simplifiedChineseFont != null)
			{
				text.font = simplifiedChineseFont;
				text.fontStyle = FontStyle.Normal;
				return;
			}
			UnityEngine.Object obj;
			if (DataManager.instance != null)
			{
				Font currentFont = DataManager.instance.GetCurrentFont();
				obj = currentFont;
			}
			else
			{
				obj = null;
			}
			if (obj == null)
			{
				LockerTexts.ApplyFont(text);
			}
			else
			{
				text.font = (Font)obj;
			}
			text.fontStyle = fontStyle2;
		}

		public LicenseMenu()
		{
			//IL_0076: Expected I4, but got I8
			Sprite[] array = new Sprite[5];
			buttonSprites = array;
			Sprite[] array2 = new Sprite[5];
			buttonHoverSprites = array2;
			buttonScales = new float[5] { 1f, 1f, 1f, 1f, 1f };
			eula = new TextAsset[5];
			labelKey = "legal.button";
			_lang = -1;
			_styles = new Dictionary<Text, FontStyle>();
		}
	}
}
