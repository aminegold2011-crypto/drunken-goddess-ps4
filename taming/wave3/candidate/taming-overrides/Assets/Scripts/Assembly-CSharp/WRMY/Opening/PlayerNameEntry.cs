using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Opening
{
	// Reconstructed clean override for WRMY.Opening.PlayerNameEntry from the recovered
	// Assembly-CSharp.dll pseudo-IL (type dump: PlayerNameEntry, RVA table in taming/tam17/evidence).
	// Every value or call target that the recovered IL lost to Cpp2IL unmanaged-memory-load /
	// unresolved-call diagnostics is explicitly marked "// HYPOTHESIS:" with the IL evidence.
	public static class PlayerNameEntry
	{
		// Recovered verbatim: .cctor initializes the 5-element array via RuntimeHelpers.InitializeArray
		// from '<PrivateImplementationDetails>'::'3F47267C91E98FD16F...' (20 bytes -> {7,12,5,6,6}).
		private static readonly int[] MaxLengthByLanguage = new int[5] { 7, 12, 5, 6, 6 };

		// HYPOTHESIS: the .cctor Color values were lost as unmanaged memory loads
		// ([181F45340] Panel, [181F45020] Edge, [181F45380] Dim, [181F45370] Warn,
		//  [181F45360] ErrorColor, [181F453B0] ButtonOn, [181F45350] ButtonOff).
		// The field names, types and order are recovered; the RGBA values below are inferred
		// from their usage (panel background, outline edge, dim rule text, warning notice,
		// error text, enabled/disabled button tint).
		private static readonly Color Panel = new Color(0.08f, 0.08f, 0.10f, 0.92f);

		private static readonly Color Edge = new Color(1f, 1f, 1f, 0.4f);

		private static readonly Color Dim = new Color(1f, 1f, 1f, 0.65f);

		private static readonly Color Warn = new Color(1f, 0.85f, 0.4f, 1f);

		private static readonly Color ErrorColor = new Color(1f, 0.35f, 0.35f, 1f);

		private static readonly Color ButtonOn = new Color(1f, 1f, 1f, 1f);

		private static readonly Color ButtonOff = new Color(1f, 1f, 1f, 0.35f);

		// HYPOTHESIS: all Text/InputField font sizes and text colors were lost
		// (unmanaged memory loads [181F44CC0], [181F45300], [181F452F0], [181F45320]).
		// Only the NewText arguments are recovered (name, parent, font, value, size, color);
		// the integer sizes and RGBA values below are inferred.
		private const int TitleFontSize = 44;

		private const int InputFontSize = 30;

		private const int InfoFontSize = 24;

		private const int ButtonFontSize = 28;

		private const int CheckFontSize = 28;

		private static readonly Color TextColor = new Color(1f, 1f, 1f, 1f);

		private static readonly Color PlaceholderColor = new Color(1f, 1f, 1f, 0.45f);

		private static readonly Color CaretColor = new Color(1f, 1f, 1f, 1f);

		private static readonly Color SelectionColor = new Color(0.4f, 0.6f, 1f, 0.5f);

		private static readonly Color CheckOverlayColor = new Color(0f, 0f, 0f, 0.6f);

		private static readonly Color ButtonFaceColor = new Color(0.2f, 0.2f, 0.25f, 1f);

		public static bool Needed
		{
			get
			{
				// Recovered: get_Needed checks DataManager.instance != null (UnityEngine.Object op_Inequality),
				// instance.nowPlayer != null, then string.IsNullOrEmpty(nowPlayer.playerName).
				if (DataManager.instance != null && DataManager.instance.nowPlayer != null)
				{
					return string.IsNullOrEmpty(DataManager.instance.nowPlayer.playerName);
				}
				return false;
			}
		}

		public static string Current
		{
			get
			{
				// Recovered: get_Current returns playerName when instance, nowPlayer and playerName are
				// all non-null, otherwise "".
				if (DataManager.instance != null && DataManager.instance.nowPlayer != null && DataManager.instance.nowPlayer.playerName != null)
				{
					return DataManager.instance.nowPlayer.playerName;
				}
				return "";
			}
		}

		public static int MaxLengthFor(int language)
		{
			// Recovered: clamp language < 0 -> 0, language > array.Length - 1 -> array.Length - 1,
			// then return MaxLengthByLanguage[index] (the trailing bounds check throws in IL only
			// because the clamp and the indexing were emitted as separate checks).
			int[] array = MaxLengthByLanguage;
			int index;
			if (language < 0)
			{
				index = 0;
			}
			else
			{
				int max = array.Length - 1;
				index = ((language > max) ? max : language);
			}
			return array[index];
		}

		public static IEnumerator Run(RectTransform parent, Font font)
		{
			// Recovered state machine ('<Run>d__13'::MoveNext):
			//   state 0: capture UIText.Language, maxLength = MaxLengthFor(language), build UI,
			//            Refresh(""), <>2__current = null, state = 1, return true.
			//   state 1: state = -1, input.ActivateInputField(), then check done; if !done yield
			//            (state = 2) else Destroy(root.gameObject) and return false.
			//   state 2: state = -1, check done; if !done yield again (state = 2) else Destroy.
			// The recovered branch order activates the field once right after the first yielded frame,
			// then waits frame by frame until done is set. HYPOTHESIS: exact loop spelling
			// (ActivateInputField once before the while, vs. inside it) because Cpp2IL merged blocks.
			bool done = false;
			string pending = null;
			int language = UIText.Language;
			int maxLength = MaxLengthFor(language);
			RectTransform root = NewRect("NameEntry", parent);
			Stretch(root, 0f);

			// HYPOTHESIS: the Vector2 transforms passed to Place/Stretch and Outline.effectDistance
			// were lost in the recovered IL (every RectTransform setter receives the same uninitialized
			// local 168 instead of the constructed vectors). Surviving float literals from MoveNext:
			// Title 0f, Box 190f and 92f, Rule 24f, Notice 40f, Error -64f, OK -118f, Check -220f,
			// checkText 0f, lineSpacing 1.3f, InputField child Stretch inset 24f (confirmed), and -2f
			// near the Outline effect. Positions/sizes/anchors below are inferred from those hints.
			Text title = NewText("Title", root, font, UIText.Get("ui.name.title"), TitleFontSize, TextColor);
			Place(title.rectTransform, 0f, 300f, 1000f, 72f);

			Image box = NewImage("Box", root, Panel);
			Place(box.rectTransform, 0f, 190f, 520f, 92f);

			// Recovered: outline = box.gameObject.AddComponent<Outline>();
			//            outline.effectColor = Edge; outline.effectDistance = lost Vector2.
			// HYPOTHESIS: effectDistance = (2, -2) (surviving literal -2f appears twice around this call).
			Outline outline = box.gameObject.AddComponent<Outline>();
			outline.effectColor = Edge;
			outline.effectDistance = new Vector2(2f, -2f);

			InputField input = box.gameObject.AddComponent<InputField>();

			// Recovered: NewText("Text", box.rectTransform, font, "", size, color); Stretch(rect, 24f) (confirmed 24f);
			//            supportRichText = false; horizontalOverflow = HorizontalWrapMode.Overflow.
			Text text = NewText("Text", box.rectTransform, font, "", InputFontSize, TextColor);
			Stretch(text.rectTransform, 24f);
			text.supportRichText = false;
			text.horizontalOverflow = HorizontalWrapMode.Overflow;

			// Recovered: NewText("Placeholder", box.rectTransform, font, UIText.Get("ui.name.placeholder"), size, color);
			//            Stretch(rect, 24f).
			Text placeholder = NewText("Placeholder", box.rectTransform, font, UIText.Get("ui.name.placeholder"), InputFontSize, PlaceholderColor);
			Stretch(placeholder.rectTransform, 24f);

			// Recovered assignments in order:
			//   input.textComponent = text; input.placeholder = placeholder; input.characterLimit = maxLength
			//   (the IL loads maxLength through the InputField class slot at +2C);
			//   input.lineType = InputField.LineType.SingleLine; input.targetGraphic = box;
			//   input.caretColor = lost color; input.customCaretColor = true; input.selectionColor = lost color.
			input.textComponent = text;
			input.placeholder = placeholder;
			input.characterLimit = maxLength;
			input.lineType = InputField.LineType.SingleLine;
			input.targetGraphic = box;
			input.caretColor = CaretColor;
			input.customCaretColor = true;
			input.selectionColor = SelectionColor;

			// Recovered: UIText.Format("ui.name.rule", new object[1] { maxLength }) - the IL creates a
			// one-element object array and boxes the int (lost il2cpp_value_box call).
			Text rule = NewText("Rule", root, font, UIText.Format("ui.name.rule", maxLength), InfoFontSize, Dim);
			Place(rule.rectTransform, 0f, 112f, 900f, 36f);

			Text notice = NewText("Notice", root, font, UIText.Get("ui.name.notice"), InfoFontSize, Warn);
			Place(notice.rectTransform, 0f, 40f, 900f, 44f);

			Text error = NewText("Error", root, font, "", InfoFontSize, ErrorColor);
			Place(error.rectTransform, 0f, -64f, 900f, 44f);

			Button ok = NewButton("OK", root, font, UIText.Get("ui.name.ok"));
			Place((RectTransform)ok.transform, 0f, -118f, 260f, 76f);

			// Recovered: check = NewImage("Check", root, lost color); Stretch(check.rectTransform, 0f)
			// (the 0.0f inset is a surviving literal, so Check is a full-parent overlay that is hidden
			// until Submit succeeds).
			Image check = NewImage("Check", root, CheckOverlayColor);
			Stretch(check.rectTransform, 0f);

			Text checkText = NewText("Text", check.rectTransform, font, "", CheckFontSize, TextColor);
			Place(checkText.rectTransform, 0f, 60f, 700f, 80f);
			// Recovered literal: checkText.lineSpacing = 1.3f.
			checkText.lineSpacing = 1.3f;

			Button yes = NewButton("Yes", check.rectTransform, font, UIText.Get("ui.name.yes"));
			Place((RectTransform)yes.transform, -110f, -20f, 180f, 64f);

			Button no = NewButton("No", check.rectTransform, font, UIText.Get("ui.name.no"));
			Place((RectTransform)no.transform, 110f, -20f, 180f, 64f);

			check.gameObject.SetActive(false);

			// Recovered listener wiring (end of state 0):
			//   input.m_OnValueChanged.AddListener(g__Refresh|0)
			//   input.m_OnDidEndEdit.AddListener(b__2)
			//   input m_Keyboard field (typed TouchScreenKeyboard in the recovered IL because Cpp2IL
			//     mis-resolved the field and used the non-generic UnityAction::.ctor; the AddListener
			//     target is <Run>g__Submit|1() -- the onSubmit event is the only remaining InputField
			//     event in sequence and HYPOTHESIS is that this token was m_OnSubmit. In the
			//     UnityEngine.UI.dll used for compilation, InputField.onSubmit is SubmitEvent :
			//     UnityEvent<string>, so the recovered parameterless UnityAction Submit is bridged
			//     through a discarding anonymous method.)
			//   no.m_OnClick.AddListener(b__3); yes.m_OnClick.AddListener(b__4)
			//   then Refresh("").
			input.onValueChanged.AddListener(Refresh);
			input.onEndEdit.AddListener(OnEndEdit);
			input.onSubmit.AddListener(delegate
			{
				Submit();
			});
			no.onClick.AddListener(OnNo);
			yes.onClick.AddListener(OnYes);

			Refresh("");

			yield return null;
			input.ActivateInputField();
			while (!done)
			{
				yield return null;
			}
			UnityEngine.Object.Destroy(root.gameObject);

			void OnEndEdit(string _)
			{
				// Recovered b__2: KeyCode 13 (Return) or KeyCode 271 (KeypadEnter) -> Submit().
				if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter))
				{
					Submit();
				}
			}

			void OnNo()
			{
				// Recovered b__3: check.gameObject.SetActive(false); input.ActivateInputField();
				check.gameObject.SetActive(false);
				input.ActivateInputField();
			}

			void OnYes()
			{
				// Recovered b__4: if (DataManager.instance != null && nowPlayer != null)
				//                     nowPlayer.playerName = pending;
				//                 done = true;
				if (DataManager.instance != null && DataManager.instance.nowPlayer != null)
				{
					DataManager.instance.nowPlayer.playerName = pending;
				}
				done = true;
			}

			void Refresh(string value)
			{
				// Recovered g__Refresh|0:
				//   clean = Clean(value);
				//   if (ok != null) {
				//       ok.interactable = clean.Length > 0;
				//       Image image = ok.image;   // HYPOTHESIS: the getter call target was lost
				//                                 // (unmanaged memory load v272 + unresolved slot)
				//                                 // while the IL still emits ldtoken UnityEngine.UI.Image
				//                                 // and checks the returned Image for null.
				//       if (image != null) image.color = clean.Length > 0 ? ButtonOn : ButtonOff;
				//   }
				//   if (error != null && error.text != null && error.text.Length > 0) error.text = "";
				string clean = Clean(value);
				if (ok != null)
				{
					ok.interactable = clean.Length > 0;
					Image image = ok.image;
					if (image != null)
					{
						image.color = ((clean.Length > 0) ? ButtonOn : ButtonOff);
					}
				}
				if (error != null && error.text != null && error.text.Length > 0)
				{
					error.text = "";
				}
			}

			void Submit()
			{
				// Recovered g__Submit|1:
				//   clean = Clean(input.m_Text);
				//   problem = Problem(clean, language);
				//   if (problem != null) {
				//       error.text = UIText.Format(problem, new object[1] { maxLength });
				//         // HYPOTHESIS: the boxed int argument and the object[] store/format call
				//         // are present but the boxing/value store target was lost
				//         // (unknown il2cpp_value_box + unresolved call 18032B9C0).
				//       input.ActivateInputField();
				//       return;
				//   }
				//   pending = clean;
				//   checkText.text = UIText.Format("ui.name.check", new object[1] { clean });
				//   check.gameObject.SetActive(true);
				string clean = Clean(input.text);
				string problem = Problem(clean, language);
				if (problem != null)
				{
					error.text = UIText.Format(problem, maxLength);
					input.ActivateInputField();
					return;
				}
				pending = clean;
				checkText.text = UIText.Format("ui.name.check", clean);
				check.gameObject.SetActive(true);
			}
		}

		public static string Clean(string value)
		{
			// Recovered: null/empty -> ""; StringBuilder(value.Length); trimmed = value.Trim();
			// for each char: non-whitespace -> Append(c), prevWhitespace = false;
			// whitespace -> if (!prevWhitespace) Append(' '), prevWhitespace = true.
			// The loop locals (flag5/flag6) encode the "previous char was whitespace" state.
			// HYPOTHESIS: the final return is StringBuilder.ToString(); the recovered IL lost the
			// StringBuilder virtual call (two unmanaged loads at the StringBuilder class slots +168/+170
			// followed by an unresolved indirect jump).
			if (string.IsNullOrEmpty(value))
			{
				return "";
			}
			StringBuilder sb = new StringBuilder(value.Length);
			string trimmed = value.Trim();
			bool previousWasWhitespace = false;
			for (int i = 0; i < trimmed.Length; i++)
			{
				char c = trimmed[i];
				if (!char.IsWhiteSpace(c))
				{
					sb.Append(c);
					previousWasWhitespace = false;
				}
				else
				{
					if (!previousWasWhitespace)
					{
						sb.Append(' ');
					}
					previousWasWhitespace = true;
				}
			}
			return sb.ToString();
		}

		public static string Problem(string name, int language)
		{
			// Recovered: IsNullOrEmpty -> "ui.name.err.empty"; Length > MaxLengthFor(language) ->
			// "ui.name.err.long"; any char failing Allowed -> "ui.name.err.chars"; otherwise null.
			// The recovered IL inlines Allowed and keeps the non-ASCII branches verbatim:
			// Hangul (c+21504 <= 11171, unsigned -> U+AC00..U+D7A3), kana (12353..12438, 12449..12538,
			// 12540), Han (19968..40959), and 12293 (U+3005).
			if (string.IsNullOrEmpty(name))
			{
				return "ui.name.err.empty";
			}
			if (name.Length > MaxLengthFor(language))
			{
				return "ui.name.err.long";
			}
			for (int i = 0; i < name.Length; i++)
			{
				if (!Allowed(name[i]))
				{
					return "ui.name.err.chars";
				}
			}
			return null;
		}

		public static bool Allowed(char c)
		{
			// Recovered non-letter branches (verbatim IL):
			//   Hangul: U+AC00..U+D7A3   (unsigned (c + 21504) <= 11171)
			//   IsKana(c): U+3041..U+3096 or U+30A1..U+30FA or U+30FC
			//   IsHan(c):  U+4E00..U+9FFF (19968..40959)
			//   c == 12293 (U+3005)
			// HYPOTHESIS: the ASCII letter branch was compiled to a native bit-test
			// ("Not implemented instruction: \"bt rcx,rax\"") over the span c - 65 <= 57
			// (65..122 = 'A'..'z'). The mask was lost in the recovered IL; we accept the
			// visible ASCII letters A-Z and a-z (the punctuation between them, [ \ ] ^ _ `,
			// is rejected).
			if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z'))
			{
				return true;
			}
			if (c >= '\uAC00' && c <= '\uD7A3')
			{
				return true;
			}
			if (IsKana(c))
			{
				return true;
			}
			if (IsHan(c))
			{
				return true;
			}
			return c == '\u3005';
		}

		private static bool IsKana(char c)
		{
			// Recovered: (uint)(c - 12353) <= 85 || (uint)(c - 12449) <= 89 || c == 12540.
			return (c >= '\u3041' && c <= '\u3096') || (c >= '\u30A1' && c <= '\u30FA') || c == '\u30FC';
		}

		private static bool IsHan(char c)
		{
			// Recovered: (c >= 19968) && ((c < 40959) || (c == 40959)).
			return c >= '\u4E00' && c <= '\u9FFF';
		}

		private static RectTransform NewRect(string name, Transform parent)
		{
			// Recovered: new GameObject(name, new Type[] { typeof(RectTransform) });
			//            if (parent != null) go.layer = parent.gameObject.layer;
			//            rt = go.transform as RectTransform; if (rt != null) rt.SetParent(parent, false);
			//            return rt;
			// HYPOTHESIS: the exact null-guard spelling (the IL contains Cpp2IL null-guard blocks
			// for every dereference and an unresolved method around the Type array handling).
			GameObject go = new GameObject(name, new Type[] { typeof(RectTransform) });
			if (parent != null)
			{
				go.layer = parent.gameObject.layer;
			}
			RectTransform rt = go.transform as RectTransform;
			if (rt != null && parent != null)
			{
				rt.SetParent(parent, false);
			}
			return rt;
		}

		private static Image NewImage(string name, Transform parent, Color color)
		{
			// Recovered: rect = NewRect(name, parent); image = rect.gameObject.AddComponent<Image>();
			//            image.color = color; return image.
			Image image = NewRect(name, parent).gameObject.AddComponent<Image>();
			image.color = color;
			return image;
		}

		private static Text NewText(string name, Transform parent, Font font, string value, int size, Color color)
		{
			// Recovered: rect = NewRect(name, parent); text = rect.gameObject.AddComponent<Text>();
			//            text.font = font; text.fontSize = size; text.color = color; text.text = value;
			//            text.alignment = (TextAnchor)4 (MiddleCenter);
			//            text.horizontalOverflow = (HorizontalWrapMode)1 (Overflow);
			//            text.verticalOverflow = (VerticalWrapMode)1 (Overflow);
			//            text.raycastTarget = false; return text.
			Text text = NewRect(name, parent).gameObject.AddComponent<Text>();
			text.font = font;
			text.fontSize = size;
			text.color = color;
			text.text = value;
			text.alignment = TextAnchor.MiddleCenter;
			text.horizontalOverflow = HorizontalWrapMode.Overflow;
			text.verticalOverflow = VerticalWrapMode.Overflow;
			text.raycastTarget = false;
			return text;
		}

		private static Button NewButton(string name, Transform parent, Font font, string label)
		{
			// Recovered: image = NewImage(name, parent, lostColor); button = image.gameObject.AddComponent<Button>();
			//            button.targetGraphic = image; button.colors = lostColorBlock;
			//            labelText = NewText("Label", image.rectTransform, font, label, lostSize, lostColor);
			//            Stretch(labelText.rectTransform); return button.
			// HYPOTHESIS: the image color, ColorBlock, label font size and label color were lost
			// (ldloca 17 / ldloca 18 / ldloc 14 / ldloc 15 never receive values in the recovered IL).
			// ColorBlock.defaultColorBlock is used because the IL passes a struct local by address
			// with no visible field stores.
			Image image = NewImage(name, parent, ButtonFaceColor);
			Button button = image.gameObject.AddComponent<Button>();
			button.targetGraphic = image;
			button.colors = ColorBlock.defaultColorBlock;
			Text labelText = NewText("Label", image.rectTransform, font, label, ButtonFontSize, TextColor);
			Stretch(labelText.rectTransform, 0f);
			return button;
		}

		private static void Stretch(RectTransform rt, float inset = 0f)
		{
			// Recovered calls: set_anchorMin, set_anchorMax, set_offsetMin, set_offsetMax, all fed
			// from the same uninitialized local in the recovered IL.
			// HYPOTHESIS: standard full-rect stretch with the inset applied on both offsets.
			rt.anchorMin = new Vector2(0f, 0f);
			rt.anchorMax = new Vector2(1f, 1f);
			rt.offsetMin = new Vector2(inset, inset);
			rt.offsetMax = new Vector2(-inset, -inset);
		}

		private static void Place(RectTransform rt, float x, float y, float w, float h)
		{
			// Recovered calls: set_pivot, set_anchorMax, set_anchorMin, set_anchoredPosition,
			// set_sizeDelta (all Vector2 arguments lost in the recovered IL).
			// HYPOTHESIS: center pivot/anchors, anchoredPosition = (x, y), sizeDelta = (w, h).
			rt.pivot = new Vector2(0.5f, 0.5f);
			rt.anchorMax = new Vector2(0.5f, 0.5f);
			rt.anchorMin = new Vector2(0.5f, 0.5f);
			rt.anchoredPosition = new Vector2(x, y);
			rt.sizeDelta = new Vector2(w, h);
		}
	}
}
