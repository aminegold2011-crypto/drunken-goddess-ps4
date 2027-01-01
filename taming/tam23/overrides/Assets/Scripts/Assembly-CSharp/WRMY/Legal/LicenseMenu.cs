using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Legal
{
	// tam23 owner agent-56: reconstructed from Assembly-CSharp.dll IL
	// (WRMY.Legal.LicenseMenu):
	//   get_Language RVA 0x1ab2d8, Awake 0x1ab330, Update 0x1ab4d0,
	//   Refresh 0x1ab61c, Open 0x1abe90, Close 0x1abf40, SetSprite 0x1abfa0,
	//   FillBody 0x1ac10c, ApplyFont 0x1ac314, .ctor 0x1ac4cc.
	// Removed Cpp2IL artifacts: the "Unmanaged memory load" decompiler-issue probes,
	// the unresolved-call note @18032B9E0 and the newobj-NullReferenceException
	// null-check lifts (mapped to ordinary null checks).
	// HYPOTHESIS markers below identify the few operations whose lifted struct
	// math / unresolved call target is recovered by intent rather than by IL text.
	// Button::m_OnClick is accessed directly in IL; the clean override uses the
	// public UnityEngine.UI.Button.onClick property (same event object).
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
			int num = PlayerPrefs.GetInt("Language", 0);
			if (num != _lang)
			{
				Refresh();
			}
			if (panel != null && panel.activeSelf && PointerInput.RightPressedThisFrame)
			{
				panel.SetActive(value: false);
			}
		}

		private void Refresh()
		{
			int lang = PlayerPrefs.GetInt("Language", 0);
			_lang = lang;
			string text = LockerTexts.Get(labelKey);
			if (buttonLabel != null)
			{
				buttonLabel.text = text;
			}
			SetSprite(buttonNormal, buttonSprites);
			SetSprite(buttonHighlight, buttonHoverSprites);
			float scale;
			if (buttonScales != null && _lang >= 0 && _lang < buttonScales.Length && buttonScales[_lang] > 0f)
			{
				scale = buttonScales[_lang];
			}
			else
			{
				scale = 1f;
			}
			if (buttonNormal != null)
			{
				// HYPOTHESIS: lifted Vector3 struct math (Vector3::oneVector fields multiplied
				// by the per-language scale) is equivalent to Vector3.one * scale.
				buttonNormal.rectTransform.localScale = Vector3.one * scale;
			}
			if (buttonHighlight != null)
			{
				// HYPOTHESIS: same lifted Vector3 math as buttonNormal above.
				buttonHighlight.rectTransform.localScale = Vector3.one * scale;
			}
			if (buttonNormal != null && openButton != null)
			{
				// HYPOTHESIS: the lifted IL type-test on openButton.transform (RectTransform)
				// falls into an unresolved native call site (@18032B9E0) on the null path;
				// mapped to `transform as RectTransform` and skipped when the cast yields null.
				RectTransform rectTransform = openButton.transform as RectTransform;
				RectTransform rectTransform2 = buttonNormal.rectTransform;
				if (rectTransform != null && rectTransform2 != null)
				{
					// HYPOTHESIS: lifted Vector2 struct math is sizeDelta * scale.
					rectTransform.sizeDelta = rectTransform2.sizeDelta * scale;
				}
			}
			if (titleText != null)
			{
				titleText.text = text;
			}
			ApplyFont(buttonLabel);
			ApplyFont(titleText);
			ApplyFont(bodyText);
			if (panel != null && panel.activeSelf)
			{
				FillBody();
			}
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
				Sprite sprite;
				if (_lang >= 0 && _lang < sprites.Length)
				{
					int lang = _lang;
					sprite = sprites[lang];
				}
				else
				{
					sprite = null;
				}
				if (sprite == null && sprites.Length > 1)
				{
					sprite = sprites[1];
				}
				if (sprite != null)
				{
					image.sprite = sprite;
					image.SetNativeSize();
				}
			}
		}

		private void FillBody()
		{
			if (bodyText == null)
			{
				return;
			}
			TextAsset textAsset = null;
			if (eula != null && _lang >= 0)
			{
				TextAsset[] array = eula;
				if (_lang < array.Length)
				{
					int lang = _lang;
					textAsset = array[lang];
				}
			}
			if (textAsset == null && eula != null && eula.Length > 1)
			{
				textAsset = eula[1];
			}
			string text;
			if (textAsset != null)
			{
				string text2 = textAsset.text;
				string text3 = text2.TrimStart('\ufeff');
				text = text3.Replace("\r", "");
			}
			else
			{
				text = "";
			}
			bodyText.text = text;
		}

		private void ApplyFont(Text text)
		{
			if (text == null)
			{
				return;
			}
			if (!_styles.ContainsKey(text))
			{
				FontStyle fontStyle = text.fontStyle;
				_styles[text] = fontStyle;
			}
			FontStyle fontStyle2 = _styles[text];
			if (_lang == 4 && simplifiedChineseFont != null)
			{
				text.font = simplifiedChineseFont;
				text.fontStyle = FontStyle.Normal;
				return;
			}
			Font font;
			if (DataManager.instance != null)
			{
				font = DataManager.instance.GetCurrentFont();
			}
			else
			{
				font = null;
			}
			if (font == null)
			{
				LockerTexts.ApplyFont(text);
			}
			else
			{
				text.font = font;
			}
			text.fontStyle = fontStyle2;
		}

		public LicenseMenu()
		{
			buttonSprites = new Sprite[5];
			buttonHoverSprites = new Sprite[5];
			buttonScales = new float[5] { 1f, 1f, 1f, 1f, 1f };
			eula = new TextAsset[5];
			labelKey = "legal.button";
			_lang = -1;
			_styles = new Dictionary<Text, FontStyle>();
		}
	}
}
